import hashlib
import json
import unicodedata
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import AuthContext, current_auth_context, require_roles
from app.models import (
    Category,
    RawTransaction,
    RawTransactionStatus,
    RawTransactionType,
    Role,
    StatementImport,
    StatementImportStatus,
    Transaction,
    TransactionSource,
)
from app.schemas import (
    ClassifyRawTransactionRequest,
    CreateImportRequest,
    ManualTransactionRequest,
    MessageResponse,
    PresignRequest,
    PresignResponse,
    RawTransactionItem,
    RawTransactionListResponse,
    ReprocessResponse,
    SaveClassifiedResponse,
    StatementImportListResponse,
    StatementImportSummary,
    LedgerDailyResponse,
    LedgerDayItem,
    AnalyticsResponse,
    BalancePoint,
    CategoryBreakdownItem,
    InOutSummary,
    TopItem,
    TransactionItem,
    TransactionListResponse,
    UpdateRawTransactionRequest,
)
from app.services.aws import build_import_s3_key, s3_client, sqs_client
from app.config import settings
from app.services.rules_engine import apply_rules_to_pending
from app.services.billing import assert_can_create_import

router = APIRouter(prefix="/imports", tags=["imports"])
inbox_router = APIRouter(prefix="/inbox", tags=["inbox"])


def _normalize_description(raw: str) -> str:
    normalized = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    return " ".join(normalized.lower().split())


def _build_dedup_key(
    tenant_id: UUID,
    tx_date: datetime,
    amount: Decimal,
    normalized_description: str,
    account_id: str | None,
) -> str:
    base = (
        f"{tenant_id}|{tx_date.date().isoformat()}|"
        f"{amount.quantize(Decimal('0.01'))}|{normalized_description}|{account_id or ''}"
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _parse_logs(value: str) -> list[str]:
    try:
        parsed = json.loads(value)
        if isinstance(parsed, list):
            return [str(item) for item in parsed]
    except json.JSONDecodeError:
        pass
    return []


def _effective_period(
    start_date: date | None,
    end_date: date | None,
    year: int | None,
    month: int | None,
) -> tuple[date | None, date | None]:
    computed_start = start_date
    computed_end = end_date

    if year is not None and month is not None:
        computed_start = date(year, month, 1)
        if month == 12:
            computed_end = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            computed_end = date(year, month + 1, 1) - timedelta(days=1)
    elif year is not None:
        computed_start = date(year, 1, 1)
        computed_end = date(year, 12, 31)

    if start_date is not None:
        computed_start = start_date
    if end_date is not None:
        computed_end = end_date

    return computed_start, computed_end


def _transactions_base_statement(
    ctx: AuthContext,
    category_id: UUID | None,
    bank_or_account: str | None,
) -> any:
    statement = select(Transaction).where(
        *_transactions_filters(ctx, category_id, bank_or_account)
    )
    return statement


def _transactions_filters(
    ctx: AuthContext,
    category_id: UUID | None,
    bank_or_account: str | None,
) -> list[any]:
    filters: list[any] = [
        Transaction.tenant_id == ctx.user.tenant_id,
        Transaction.user_id == ctx.user.id,
    ]
    if category_id is not None:
        filters.append(Transaction.category_id == category_id)
    if bank_or_account:
        lookup = f"%{bank_or_account.lower()}%"
        filters.append(
            or_(
                Transaction.bank_name.ilike(lookup),
                Transaction.account_masked.ilike(lookup),
                Transaction.account_id.ilike(lookup),
            )
        )
    return filters


def _import_to_summary(item: StatementImport) -> StatementImportSummary:
    return StatementImportSummary(
        id=item.id,
        tenant_id=item.tenant_id,
        user_id=item.user_id,
        status=item.status,
        bank_name=item.bank_name,
        account_masked=item.account_masked,
        period_start=item.period_start,
        period_end=item.period_end,
        s3_key=item.s3_key,
        file_hash=item.file_hash,
        logs=_parse_logs(item.logs),
        method=item.method,
        error_message=item.error_message,
        created_at=item.created_at,
        updated_at=item.updated_at,
        started_at=item.started_at,
        finished_at=item.finished_at,
    )


def _enqueue_import(import_id: UUID, tenant_id: UUID, user_id: UUID, s3_key: str, method: str) -> None:
    if not settings.sqs_queue_url:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="SQS_QUEUE_URL não configurada")
    payload = {
        "import_id": str(import_id),
        "tenant_id": str(tenant_id),
        "user_id": str(user_id),
        "s3_key": s3_key,
        "method": method,
    }
    sqs = sqs_client()
    try:
        sqs.send_message(QueueUrl=settings.sqs_queue_url, MessageBody=json.dumps(payload))
    except (ClientError, BotoCoreError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Falha ao enfileirar importação") from exc


@router.post("/presign", response_model=PresignResponse)
def presign_upload(payload: PresignRequest, ctx: AuthContext = Depends(current_auth_context)) -> PresignResponse:
    if not settings.s3_bucket:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="S3_BUCKET não configurado")

    key = build_import_s3_key(str(ctx.user.tenant_id), str(ctx.user.id), payload.filename)
    s3 = s3_client()

    try:
        url = s3.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": settings.s3_bucket,
                "Key": key,
                "ContentType": payload.content_type,
                "ServerSideEncryption": "AES256",
            },
            ExpiresIn=settings.s3_presign_expiration_seconds,
        )
    except (ClientError, BotoCoreError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Falha ao gerar URL de upload") from exc

    return PresignResponse(url=url, key=key, expires_in=settings.s3_presign_expiration_seconds)


@router.post("", response_model=StatementImportSummary, status_code=status.HTTP_202_ACCEPTED)
def create_import(
    payload: CreateImportRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> StatementImportSummary:
    assert_can_create_import(db, ctx.user)

    duplicate = db.scalar(
        select(StatementImport).where(
            StatementImport.tenant_id == ctx.user.tenant_id,
            StatementImport.file_hash == payload.file_hash,
            StatementImport.status == StatementImportStatus.DONE,
        )
    )
    if duplicate is not None:
        return _import_to_summary(duplicate)

    logs = ["Upload recebido", "Importação enfileirada"]
    item = StatementImport(
        tenant_id=ctx.user.tenant_id,
        user_id=ctx.user.id,
        status=StatementImportStatus.PROCESSING,
        bank_name=payload.bank_name,
        account_masked=payload.account_masked,
        s3_key=payload.s3_key,
        file_hash=payload.file_hash,
        logs=json.dumps(logs),
        method=payload.method,
        started_at=datetime.now(UTC),
    )
    db.add(item)
    db.flush()

    _enqueue_import(item.id, item.tenant_id, item.user_id, item.s3_key, item.method)
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "imports.create",
        "resource": "statement_import",
        "payload": {"import_id": str(item.id), "method": item.method},
    }

    db.refresh(item)
    return _import_to_summary(item)


@router.get("", response_model=StatementImportListResponse)
def list_imports(
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> StatementImportListResponse:
    rows = db.scalars(
        select(StatementImport)
        .where(StatementImport.tenant_id == ctx.user.tenant_id)
        .order_by(StatementImport.created_at.desc())
        .limit(100)
    ).all()
    return StatementImportListResponse(items=[_import_to_summary(row) for row in rows])


@router.get("/{import_id}", response_model=StatementImportSummary)
def get_import(import_id: UUID, db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> StatementImportSummary:
    item = db.scalar(
        select(StatementImport).where(
            StatementImport.id == import_id,
            StatementImport.tenant_id == ctx.user.tenant_id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Importação não encontrada")
    return _import_to_summary(item)


@router.delete("/{import_id}", response_model=MessageResponse)
def delete_import(
    import_id: UUID,
    request: Request,
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> MessageResponse:
    item = db.scalar(
        select(StatementImport).where(
            StatementImport.id == import_id,
            StatementImport.tenant_id == ctx.user.tenant_id,
            StatementImport.user_id == ctx.user.id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Importação não encontrada")

    saved_count = db.scalar(
        select(func.count()).select_from(RawTransaction).where(
            RawTransaction.tenant_id == ctx.user.tenant_id,
            RawTransaction.user_id == ctx.user.id,
            RawTransaction.import_id == import_id,
            RawTransaction.status == RawTransactionStatus.SAVED,
        )
    ) or 0

    if saved_count > 0 and not force:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Este extrato possui {saved_count} lançamento(s) já salvo(s). Confirme a exclusão com force=true.",
        )

    db.execute(
        delete(RawTransaction).where(
            RawTransaction.tenant_id == ctx.user.tenant_id,
            RawTransaction.user_id == ctx.user.id,
            RawTransaction.import_id == import_id,
            RawTransaction.status != RawTransactionStatus.SAVED,
        )
    )
    db.delete(item)
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "imports.delete",
        "resource": "statement_import",
        "payload": {"import_id": str(import_id), "force": force, "saved_count": saved_count},
    }
    return MessageResponse(message="Extrato excluído")


@inbox_router.get("/raw-transactions", response_model=RawTransactionListResponse)
def list_raw_transactions(
    status_filter: str = Query(default="all", pattern="^(all|pending|classified)$"),
    bank_or_account: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> RawTransactionListResponse:
    result = apply_rules_to_pending(db, tenant_id=ctx.user.tenant_id, user_id=ctx.user.id)
    if result["classified"] > 0:
        db.commit()

    statement = select(RawTransaction).where(
        RawTransaction.tenant_id == ctx.user.tenant_id,
        RawTransaction.status != RawTransactionStatus.SAVED,
    )

    if status_filter == "pending":
        statement = statement.where(RawTransaction.status == RawTransactionStatus.PENDING)
    if status_filter == "classified":
        statement = statement.where(RawTransaction.status == RawTransactionStatus.CLASSIFIED)

    if bank_or_account:
        lookup = f"%{bank_or_account.lower()}%"
        statement = statement.where(
            or_(
                RawTransaction.bank_name.ilike(lookup),
                RawTransaction.account_masked.ilike(lookup),
                RawTransaction.account_id.ilike(lookup),
            )
        )

    if q:
        lookup = f"%{q.lower()}%"
        statement = statement.where(
            or_(
                RawTransaction.description.ilike(lookup),
                RawTransaction.normalized_description.ilike(lookup),
            )
        )

    rows = db.scalars(statement.order_by(RawTransaction.date.desc()).limit(500)).all()
    category_ids = [row.category_id for row in rows if row.category_id is not None]
    categories = db.scalars(
        select(Category).where(Category.id.in_(category_ids), Category.tenant_id == ctx.user.tenant_id)
    ).all() if category_ids else []
    category_map = {category.id: category.name for category in categories}

    return RawTransactionListResponse(
        items=[
            RawTransactionItem(
                id=row.id,
                import_id=row.import_id,
                date=row.date,
                description=row.description,
                amount=row.amount,
                type=row.type,
                account_id=row.account_id,
                bank_name=row.bank_name,
                account_masked=row.account_masked,
                category_id=row.category_id,
                category_name=category_map.get(row.category_id) if row.category_id else None,
                normalized_description=row.normalized_description,
                status=row.status,
            )
            for row in rows
        ]
    )


@inbox_router.patch("/raw-transactions/{raw_id}", response_model=RawTransactionItem)
def update_raw_transaction(
    raw_id: UUID,
    payload: UpdateRawTransactionRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> RawTransactionItem:
    row = db.scalar(
        select(RawTransaction).where(
            RawTransaction.id == raw_id,
            RawTransaction.tenant_id == ctx.user.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lançamento não encontrado")

    row.description = payload.description
    row.normalized_description = _normalize_description(payload.description)
    row.dedup_key = _build_dedup_key(ctx.user.tenant_id, row.date, row.amount, row.normalized_description, row.account_id)
    db.commit()
    db.refresh(row)

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "inbox.raw.update",
        "resource": "raw_transaction",
        "payload": {"raw_id": str(row.id)},
    }

    return RawTransactionItem(
        id=row.id,
        import_id=row.import_id,
        date=row.date,
        description=row.description,
        amount=row.amount,
        type=row.type,
        account_id=row.account_id,
        bank_name=row.bank_name,
        account_masked=row.account_masked,
        category_id=row.category_id,
        category_name=None,
        normalized_description=row.normalized_description,
        status=row.status,
    )


@inbox_router.patch("/raw-transactions/{raw_id}/classify", response_model=RawTransactionItem)
def classify_raw_transaction(
    raw_id: UUID,
    payload: ClassifyRawTransactionRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> RawTransactionItem:
    row = db.scalar(
        select(RawTransaction).where(
            RawTransaction.id == raw_id,
            RawTransaction.tenant_id == ctx.user.tenant_id,
            RawTransaction.user_id == ctx.user.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lançamento não encontrado")

    category = db.scalar(
        select(Category).where(
            Category.id == payload.category_id,
            Category.tenant_id == ctx.user.tenant_id,
            Category.user_id == ctx.user.id,
        )
    )
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoria não encontrada")

    row.category_id = category.id
    row.status = RawTransactionStatus.CLASSIFIED
    db.commit()
    db.refresh(row)

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "inbox.raw.classify",
        "resource": "raw_transaction",
        "payload": {"raw_id": str(row.id), "category_id": str(category.id)},
    }

    return RawTransactionItem(
        id=row.id,
        import_id=row.import_id,
        date=row.date,
        description=row.description,
        amount=row.amount,
        type=row.type,
        account_id=row.account_id,
        bank_name=row.bank_name,
        account_masked=row.account_masked,
        category_id=row.category_id,
        category_name=category.name,
        normalized_description=row.normalized_description,
        status=row.status,
    )


@inbox_router.post("/save-classified", response_model=SaveClassifiedResponse)
def save_classified(
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> SaveClassifiedResponse:
    rows = db.scalars(
        select(RawTransaction).where(
            RawTransaction.tenant_id == ctx.user.tenant_id,
            RawTransaction.user_id == ctx.user.id,
            RawTransaction.status == RawTransactionStatus.CLASSIFIED,
        )
    ).all()

    saved = 0
    for row in rows:
        db.add(
            Transaction(
                tenant_id=ctx.user.tenant_id,
                user_id=ctx.user.id,
                date=row.date,
                description=row.description,
                amount=row.amount,
                type=row.type,
                category_id=row.category_id,
                account_id=row.account_id,
                bank_name=row.bank_name,
                account_masked=row.account_masked,
                source=TransactionSource.IMPORT if row.import_id is not None else TransactionSource.MANUAL,
            )
        )
        row.status = RawTransactionStatus.SAVED
        saved += 1

    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "inbox.save_classified",
        "resource": "transaction",
        "payload": {"saved": saved},
    }
    return SaveClassifiedResponse(saved=saved)


@inbox_router.post("/manual", response_model=RawTransactionItem, status_code=status.HTTP_201_CREATED)
def create_manual_raw_transaction(
    payload: ManualTransactionRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> RawTransactionItem:
    category_name: str | None = None
    if payload.category_id is not None:
        category = db.scalar(
            select(Category).where(
                Category.id == payload.category_id,
                Category.tenant_id == ctx.user.tenant_id,
                Category.user_id == ctx.user.id,
            )
        )
        if category is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoria não encontrada")
        category_name = category.name

    normalized_description = _normalize_description(payload.description)
    dedup_key = _build_dedup_key(
        ctx.user.tenant_id,
        payload.date,
        payload.amount,
        normalized_description,
        payload.account_id,
    )

    row = RawTransaction(
        tenant_id=ctx.user.tenant_id,
        user_id=ctx.user.id,
        import_id=None,
        date=payload.date,
        description=payload.description,
        amount=payload.amount,
        type=payload.type,
        account_id=payload.account_id,
        bank_name=payload.bank_name,
        account_masked=payload.account_masked,
        category_id=payload.category_id,
        normalized_description=normalized_description,
        dedup_key=dedup_key,
        status=RawTransactionStatus.CLASSIFIED,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "inbox.manual.create",
        "resource": "raw_transaction",
        "payload": {"raw_id": str(row.id)},
    }

    return RawTransactionItem(
        id=row.id,
        import_id=row.import_id,
        date=row.date,
        description=row.description,
        amount=row.amount,
        type=row.type,
        account_id=row.account_id,
        bank_name=row.bank_name,
        account_masked=row.account_masked,
        category_id=row.category_id,
        category_name=category_name,
        normalized_description=row.normalized_description,
        status=row.status,
    )


@inbox_router.get("/transactions", response_model=TransactionListResponse)
def list_transactions(
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> TransactionListResponse:
    rows = db.scalars(
        select(Transaction)
        .where(Transaction.tenant_id == ctx.user.tenant_id, Transaction.user_id == ctx.user.id)
        .order_by(Transaction.date.desc())
        .limit(500)
    ).all()
    category_ids = [row.category_id for row in rows if row.category_id is not None]
    categories = db.scalars(
        select(Category).where(Category.id.in_(category_ids), Category.tenant_id == ctx.user.tenant_id)
    ).all() if category_ids else []
    category_map = {item.id: item.name for item in categories}

    return TransactionListResponse(
        items=[
            TransactionItem(
                id=item.id,
                date=item.date,
                description=item.description,
                amount=item.amount,
                type=item.type,
                category_id=item.category_id,
                category_name=category_map.get(item.category_id) if item.category_id else None,
                account_id=item.account_id,
                bank_name=item.bank_name,
                account_masked=item.account_masked,
                source=item.source,
                created_at=item.created_at,
            )
            for item in rows
        ]
    )


@inbox_router.get("/ledger/daily", response_model=LedgerDailyResponse)
def ledger_daily(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    year: int | None = Query(default=None, ge=1970, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    bank_or_account: str | None = Query(default=None),
    category_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> LedgerDailyResponse:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Período inválido")

    period_start, period_end = _effective_period(start_date, end_date, year, month)

    base = select(Transaction).where(
        Transaction.tenant_id == ctx.user.tenant_id,
        Transaction.user_id == ctx.user.id,
    )

    if category_id is not None:
        base = base.where(Transaction.category_id == category_id)

    if bank_or_account:
        lookup = f"%{bank_or_account.lower()}%"
        base = base.where(
            or_(
                Transaction.bank_name.ilike(lookup),
                Transaction.account_masked.ilike(lookup),
                Transaction.account_id.ilike(lookup),
            )
        )

    opening_balance = Decimal("0.00")
    if period_start is not None:
        start_dt = datetime.combine(period_start, datetime.min.time(), tzinfo=UTC)
        before_rows = db.scalars(base.where(Transaction.date < start_dt)).all()
        opening_balance = sum((Decimal(str(item.amount)) for item in before_rows), Decimal("0.00"))

    scoped = base
    if period_start is not None:
        start_dt = datetime.combine(period_start, datetime.min.time(), tzinfo=UTC)
        scoped = scoped.where(Transaction.date >= start_dt)
    if period_end is not None:
        end_dt = datetime.combine(period_end + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
        scoped = scoped.where(Transaction.date < end_dt)

    rows = db.scalars(scoped.order_by(Transaction.date.asc(), Transaction.created_at.asc())).all()

    category_ids = [item.category_id for item in rows if item.category_id is not None]
    categories = (
        db.scalars(select(Category).where(Category.id.in_(category_ids), Category.tenant_id == ctx.user.tenant_id)).all()
        if category_ids
        else []
    )
    category_map = {item.id: item.name for item in categories}

    grouped: dict[date, list[Transaction]] = {}
    for row in rows:
        day_key = row.date.astimezone(UTC).date()
        grouped.setdefault(day_key, []).append(row)

    running_balance = opening_balance
    days: list[LedgerDayItem] = []
    for day_key in sorted(grouped.keys()):
        day_rows = grouped[day_key]
        total_in = sum((Decimal(str(item.amount)) for item in day_rows if item.type == RawTransactionType.IN), Decimal("0.00"))
        total_out = sum((abs(Decimal(str(item.amount))) for item in day_rows if item.type == RawTransactionType.OUT), Decimal("0.00"))
        movement = sum((Decimal(str(item.amount)) for item in day_rows), Decimal("0.00"))

        bank_or_account_label = next(
            (
                item.bank_name
                or item.account_masked
                or item.account_id
                for item in day_rows
                if item.bank_name or item.account_masked or item.account_id
            ),
            None,
        )

        day_entries = [
            TransactionItem(
                id=item.id,
                date=item.date,
                description=item.description,
                amount=item.amount,
                type=item.type,
                category_id=item.category_id,
                category_name=category_map.get(item.category_id) if item.category_id else None,
                account_id=item.account_id,
                bank_name=item.bank_name,
                account_masked=item.account_masked,
                source=item.source,
                created_at=item.created_at,
            )
            for item in day_rows
        ]

        previous = running_balance
        current = previous + movement
        days.append(
            LedgerDayItem(
                date=datetime.combine(day_key, datetime.min.time(), tzinfo=UTC),
                bank_or_account=bank_or_account_label,
                previous_balance=previous,
                total_in=total_in,
                total_out=total_out,
                movement=movement,
                current_balance=current,
                entries=day_entries,
            )
        )
        running_balance = current

    return LedgerDailyResponse(items=days)


@inbox_router.get("/analytics", response_model=AnalyticsResponse)
def analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    year: int | None = Query(default=None, ge=1970, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    bank_or_account: str | None = Query(default=None),
    category_id: UUID | None = Query(default=None),
    top_limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> AnalyticsResponse:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Período inválido")

    period_start, period_end = _effective_period(start_date, end_date, year, month)

    base_filters = _transactions_filters(ctx, category_id, bank_or_account)

    month_year = year if year is not None else datetime.now(UTC).year
    month_value = month if month is not None else datetime.now(UTC).month
    month_start = datetime(month_year, month_value, 1, tzinfo=UTC)
    if month_value == 12:
        month_end = datetime(month_year + 1, 1, 1, tzinfo=UTC)
    else:
        month_end = datetime(month_year, month_value + 1, 1, tzinfo=UTC)

    year_start = datetime(month_year, 1, 1, tzinfo=UTC)
    year_end = datetime(month_year + 1, 1, 1, tzinfo=UTC)

    monthly_in_raw, monthly_out_raw = db.execute(
        select(
            func.coalesce(func.sum(Transaction.amount).filter(Transaction.type == RawTransactionType.IN), 0),
            func.coalesce(func.sum(func.abs(Transaction.amount)).filter(Transaction.type == RawTransactionType.OUT), 0),
        ).where(*base_filters, Transaction.date >= month_start, Transaction.date < month_end)
    ).one()

    yearly_in_raw, yearly_out_raw = db.execute(
        select(
            func.coalesce(func.sum(Transaction.amount).filter(Transaction.type == RawTransactionType.IN), 0),
            func.coalesce(func.sum(func.abs(Transaction.amount)).filter(Transaction.type == RawTransactionType.OUT), 0),
        ).where(*base_filters, Transaction.date >= year_start, Transaction.date < year_end)
    ).one()

    monthly_in = Decimal(str(monthly_in_raw or 0))
    monthly_out = Decimal(str(monthly_out_raw or 0))
    yearly_in = Decimal(str(yearly_in_raw or 0))
    yearly_out = Decimal(str(yearly_out_raw or 0))

    scoped_filters = list(base_filters)
    if period_start is not None:
        scoped_filters.append(Transaction.date >= datetime.combine(period_start, datetime.min.time(), tzinfo=UTC))
    if period_end is not None:
        scoped_filters.append(Transaction.date < datetime.combine(period_end + timedelta(days=1), datetime.min.time(), tzinfo=UTC))

    day_expr = func.date_trunc("day", Transaction.date)
    evolution_grouped = db.execute(
        select(
            day_expr.label("day"),
            func.sum(Transaction.amount).label("movement"),
        )
        .where(*scoped_filters)
        .group_by(day_expr)
        .order_by(day_expr.asc())
    ).all()

    opening_balance = Decimal("0.00")
    if period_start is not None:
        opening_balance_raw = db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                *base_filters,
                Transaction.date < datetime.combine(period_start, datetime.min.time(), tzinfo=UTC),
            )
        )
        opening_balance = Decimal(str(opening_balance_raw or 0))

    balance_points: list[BalancePoint] = []
    running = opening_balance
    for day_value, movement in evolution_grouped:
        running += Decimal(str(movement or 0))
        balance_points.append(BalancePoint(date=day_value, balance=running))

    category_rows = db.execute(
        select(
            Category.id,
            Category.name,
            func.sum(Transaction.amount).label("total"),
            func.sum(func.abs(Transaction.amount)).label("absolute_total"),
        )
        .select_from(Transaction)
        .join(Category, Category.id == Transaction.category_id, isouter=True)
        .where(*scoped_filters)
        .group_by(Category.id, Category.name)
        .order_by(func.sum(func.abs(Transaction.amount)).desc())
        .limit(20)
    ).all()

    category_breakdown = [
        CategoryBreakdownItem(
            category_id=row[0],
            category_name=row[1] or "Sem categoria",
            total=Decimal(str(row[2] or 0)),
            absolute_total=Decimal(str(row[3] or 0)),
        )
        for row in category_rows
    ]

    expense_rows = db.execute(
        select(
            Transaction.description.label("label"),
            func.sum(func.abs(Transaction.amount)).label("total"),
        )
        .where(*scoped_filters, Transaction.type == RawTransactionType.OUT)
        .group_by(Transaction.description)
        .order_by(func.sum(func.abs(Transaction.amount)).desc())
        .limit(top_limit)
    ).all()

    income_rows = db.execute(
        select(
            Transaction.description.label("label"),
            func.sum(Transaction.amount).label("total"),
        )
        .where(*scoped_filters, Transaction.type == RawTransactionType.IN)
        .group_by(Transaction.description)
        .order_by(func.sum(Transaction.amount).desc())
        .limit(top_limit)
    ).all()

    return AnalyticsResponse(
        monthly=InOutSummary(period_label=f"{month_value:02d}/{month_year}", total_in=monthly_in, total_out=monthly_out),
        yearly=InOutSummary(period_label=str(month_year), total_in=yearly_in, total_out=yearly_out),
        balance_evolution=balance_points,
        category_breakdown=category_breakdown,
        top_expenses=[TopItem(label=row[0], total=Decimal(str(row[1] or 0))) for row in expense_rows],
        top_incomes=[TopItem(label=row[0], total=Decimal(str(row[1] or 0))) for row in income_rows],
    )


@inbox_router.delete("/raw-transactions/{raw_id}", response_model=MessageResponse)
def delete_raw_transaction(
    raw_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> MessageResponse:
    row = db.scalar(
        select(RawTransaction).where(
            RawTransaction.id == raw_id,
            RawTransaction.tenant_id == ctx.user.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lançamento não encontrado")

    db.execute(delete(RawTransaction).where(RawTransaction.id == raw_id, RawTransaction.tenant_id == ctx.user.tenant_id))
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "inbox.raw.delete",
        "resource": "raw_transaction",
        "payload": {"raw_id": str(raw_id)},
    }
    return MessageResponse(message="Lançamento excluído")


admin_import_router = APIRouter(prefix="/admin/imports", tags=["admin-imports"])


@admin_import_router.get("", response_model=StatementImportListResponse)
def admin_list_imports(
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.BILLING, Role.SUPPORT, Role.OPS])),
) -> StatementImportListResponse:
    rows = db.scalars(
        select(StatementImport)
        .where(StatementImport.tenant_id == ctx.user.tenant_id)
        .order_by(StatementImport.created_at.desc())
        .limit(200)
    ).all()
    return StatementImportListResponse(items=[_import_to_summary(row) for row in rows])


@admin_import_router.get("/{import_id}", response_model=StatementImportSummary)
def admin_get_import(
    import_id: UUID,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.BILLING, Role.SUPPORT, Role.OPS])),
) -> StatementImportSummary:
    item = db.scalar(
        select(StatementImport).where(
            StatementImport.id == import_id,
            StatementImport.tenant_id == ctx.user.tenant_id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Importação não encontrada")
    return _import_to_summary(item)


@admin_import_router.post("/{import_id}/reprocess", response_model=ReprocessResponse)
def reprocess_import(
    import_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.BILLING, Role.SUPPORT, Role.OPS])),
) -> ReprocessResponse:
    item = db.scalar(
        select(StatementImport).where(
            StatementImport.id == import_id,
            StatementImport.tenant_id == ctx.user.tenant_id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Importação não encontrada")

    if item.status == StatementImportStatus.PROCESSING:
        return ReprocessResponse(message="Importação já em processamento", import_id=item.id)

    item.status = StatementImportStatus.PROCESSING
    item.error_message = None
    logs = _parse_logs(item.logs)
    logs.append("Reprocessamento solicitado pelo admin")
    item.logs = json.dumps(logs)
    item.started_at = datetime.now(UTC)
    item.finished_at = None
    db.flush()

    _enqueue_import(item.id, item.tenant_id, item.user_id, item.s3_key, item.method)
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.import.reprocess",
        "resource": "statement_import",
        "payload": {"import_id": str(item.id)},
    }
    return ReprocessResponse(message="Importação reenfileirada", import_id=item.id)
