import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BytesIO, StringIO
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import AuthContext, current_auth_context, require_roles
from app.models import (
    CostCenter,
    Counterparty,
    PlanCode,
    Role,
    Subscription,
    SubscriptionEvent,
    SubscriptionStatus,
    Transaction,
)
from app.schemas import (
    BillingCheckoutRequest,
    BillingCheckoutResponse,
    BillingEventItem,
    BillingEventListResponse,
    BillingOverviewResponse,
    CostCenterCreateRequest,
    CostCenterItem,
    CostCenterListResponse,
    CounterpartyCreateRequest,
    CounterpartyItem,
    CounterpartyListResponse,
    MessageResponse,
    MonthlyReportItem,
    MonthlyReportResponse,
    PlanInfo,
    PlanListResponse,
    PlanLimits,
    ProCostCenterReportItem,
    ProCostCenterReportResponse,
    ProCounterpartyReportItem,
    ProCounterpartyReportResponse,
    SubscriptionSummary,
    TransactionLinkRequest,
    UsageSnapshot,
)
from app.services.billing import (
    PLAN_CATALOG,
    assert_can_create_import,
    assert_pro_mei_access,
    create_checkout_subscription,
    fetch_checkout_subscription,
    get_or_create_subscription,
    map_mp_status,
    plan_limits,
    usage_snapshot,
    webhook_signature_valid,
)

router = APIRouter(prefix="/billing", tags=["billing"])
admin_router = APIRouter(prefix="/admin/billing", tags=["admin-billing"])
pro_router = APIRouter(prefix="/pro", tags=["pro"])
mei_router = APIRouter(prefix="/mei", tags=["mei"])


def _subscription_summary(db: Session, subscription: Subscription) -> SubscriptionSummary:
    limits = plan_limits(subscription.plan_code)
    usage = usage_snapshot(db, tenant_id=subscription.tenant_id, user_id=subscription.user_id)
    can_create_imports = subscription.status not in {SubscriptionStatus.CANCELED, SubscriptionStatus.PAST_DUE}

    history_access_until = None
    if subscription.status == SubscriptionStatus.PAST_DUE and subscription.grace_until is not None:
        history_access_until = subscription.grace_until

    return SubscriptionSummary(
        plan_code=subscription.plan_code,
        status=subscription.status,
        mercadopago_subscription_id=subscription.mercadopago_subscription_id,
        current_period_start=subscription.current_period_start,
        current_period_end=subscription.current_period_end,
        grace_until=subscription.grace_until,
        history_access_until=history_access_until,
        can_create_imports=can_create_imports,
        limits=PlanLimits(
            imports_per_month=int(limits["imports_per_month"]),
            max_accounts=int(limits["max_accounts"]),
            max_rules=int(limits["max_rules"]),
            pro_mei=bool(limits["pro_mei"]),
        ),
        usage=UsageSnapshot(
            imports_this_month=usage["imports_this_month"],
            rules_count=usage["rules_count"],
            accounts_count=usage["accounts_count"],
        ),
    )


def _plan_info(code: PlanCode) -> PlanInfo:
    info = PLAN_CATALOG[code]
    return PlanInfo(
        code=code,
        name=str(info["name"]),
        price_monthly=Decimal(str(info["price_monthly"])),
        limits=PlanLimits(
            imports_per_month=int(info["imports_per_month"]),
            max_accounts=int(info["max_accounts"]),
            max_rules=int(info["max_rules"]),
            pro_mei=bool(info["pro_mei"]),
        ),
    )


def _event_to_item(item: SubscriptionEvent) -> BillingEventItem:
    return BillingEventItem(
        id=item.id,
        external_event_id=item.external_event_id,
        event_type=item.event_type,
        status=item.status,
        error_message=item.error_message,
        processed_at=item.processed_at,
        reprocess_count=item.reprocess_count,
        created_at=item.created_at,
    )


@router.get("/plans", response_model=PlanListResponse)
def list_plans() -> PlanListResponse:
    return PlanListResponse(items=[_plan_info(PlanCode.BASIC), _plan_info(PlanCode.PRO_MEI)])


@router.get("/subscription", response_model=BillingOverviewResponse)
def get_subscription(db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> BillingOverviewResponse:
    subscription = get_or_create_subscription(db, tenant_id=ctx.user.tenant_id, user_id=ctx.user.id)
    db.commit()
    db.refresh(subscription)
    return BillingOverviewResponse(subscription=_subscription_summary(db, subscription), plans=[_plan_info(PlanCode.BASIC), _plan_info(PlanCode.PRO_MEI)])


@router.post("/checkout", response_model=BillingCheckoutResponse)
def create_checkout(
    payload: BillingCheckoutRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> BillingCheckoutResponse:
    subscription = get_or_create_subscription(db, tenant_id=ctx.user.tenant_id, user_id=ctx.user.id)

    mp_response = create_checkout_subscription(
        plan_code=payload.plan_code,
        user=ctx.user,
        callback_url=settings.mercado_pago_checkout_back_url,
    )

    mp_subscription_id = str(mp_response.get("id") or "")
    init_point = str(mp_response.get("init_point") or "")
    if not mp_subscription_id or not init_point:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Resposta inválida do checkout Mercado Pago")

    subscription.plan_code = payload.plan_code
    subscription.status = SubscriptionStatus.PENDING
    subscription.mercadopago_subscription_id = mp_subscription_id
    subscription.last_event_at = datetime.now(UTC)
    db.add(subscription)
    db.commit()
    db.refresh(subscription)

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "billing.checkout.create",
        "resource": "subscription",
        "payload": {"plan_code": payload.plan_code.value, "mp_subscription_id": mp_subscription_id},
    }

    return BillingCheckoutResponse(checkout_url=init_point, subscription=_subscription_summary(db, subscription))


@router.get("/events", response_model=BillingEventListResponse)
def list_billing_events(db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> BillingEventListResponse:
    subscription = get_or_create_subscription(db, tenant_id=ctx.user.tenant_id, user_id=ctx.user.id)
    rows = db.scalars(
        select(SubscriptionEvent)
        .where(SubscriptionEvent.subscription_id == subscription.id)
        .order_by(SubscriptionEvent.created_at.desc())
        .limit(100)
    ).all()
    return BillingEventListResponse(items=[_event_to_item(item) for item in rows])


@router.post("/webhook/mercadopago", response_model=MessageResponse)
async def webhook_mercadopago(request: Request, db: Session = Depends(get_db)) -> MessageResponse:
    raw_body = await request.body()
    if not webhook_signature_valid(raw_body, request.headers.get("x-signature")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Assinatura de webhook inválida")

    payload = json.loads(raw_body.decode("utf-8") or "{}")
    event_type = str(payload.get("type") or payload.get("action") or "unknown")
    external_event_id = str(payload.get("id") or payload.get("event_id") or "")
    data_id = str((payload.get("data") or {}).get("id") or "")
    if not external_event_id:
        external_event_id = f"{event_type}:{data_id}:{hash(raw_body)}"

    event = SubscriptionEvent(
        external_event_id=external_event_id,
        event_type=event_type,
        status="received",
        payload=raw_body.decode("utf-8", errors="ignore"),
    )
    db.add(event)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return MessageResponse(message="Evento já processado (idempotente)")

    try:
        mp_subscription = fetch_checkout_subscription(data_id) if data_id else {}
        mp_subscription_id = str(mp_subscription.get("id") or data_id)
        external_reference = str(mp_subscription.get("external_reference") or "")

        subscription = db.scalar(
            select(Subscription).where(Subscription.mercadopago_subscription_id == mp_subscription_id)
        )

        if subscription is None and external_reference:
            reference_parts = external_reference.split("|")
            if len(reference_parts) >= 3:
                tenant_id = UUID(reference_parts[0])
                user_id = UUID(reference_parts[1])
                plan_code = PlanCode(reference_parts[2])
                subscription = get_or_create_subscription(db, tenant_id=tenant_id, user_id=user_id)
                subscription.plan_code = plan_code
                subscription.mercadopago_subscription_id = mp_subscription_id

        if subscription is not None:
            subscription.status = map_mp_status(str(mp_subscription.get("status") or payload.get("status")))
            now = datetime.now(UTC)
            subscription.last_event_at = now
            if subscription.status == SubscriptionStatus.PAST_DUE:
                subscription.grace_until = now + timedelta(days=settings.billing_grace_days)
            else:
                subscription.grace_until = None

            if mp_subscription.get("next_payment_date"):
                subscription.current_period_end = datetime.fromisoformat(
                    str(mp_subscription["next_payment_date"]).replace("Z", "+00:00")
                )

            event.tenant_id = subscription.tenant_id
            event.subscription_id = subscription.id

        event.status = "processed"
        event.processed_at = datetime.now(UTC)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        event.status = "failed"
        event.error_message = str(exc)
        event.reprocess_count += 1
        db.commit()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Falha ao processar webhook") from exc

    return MessageResponse(message="Webhook processado")


@admin_router.get("/subscriptions", response_model=BillingEventListResponse)
def admin_list_subscriptions_timeline(
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.BILLING, Role.SUPPORT, Role.OPS])),
) -> BillingEventListResponse:
    rows = db.scalars(
        select(SubscriptionEvent)
        .where(SubscriptionEvent.tenant_id == ctx.user.tenant_id)
        .order_by(SubscriptionEvent.created_at.desc())
        .limit(200)
    ).all()
    return BillingEventListResponse(items=[_event_to_item(item) for item in rows])


@admin_router.get("/webhooks", response_model=BillingEventListResponse)
def admin_list_webhooks(
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.BILLING, Role.SUPPORT, Role.OPS])),
) -> BillingEventListResponse:
    rows = db.scalars(select(SubscriptionEvent).order_by(SubscriptionEvent.created_at.desc()).limit(300)).all()
    return BillingEventListResponse(items=[_event_to_item(item) for item in rows])


@admin_router.post("/webhooks/{event_id}/reprocess", response_model=MessageResponse)
def admin_reprocess_webhook(
    event_id: UUID,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.BILLING, Role.SUPPORT, Role.OPS])),
) -> MessageResponse:
    event = db.scalar(select(SubscriptionEvent).where(SubscriptionEvent.id == event_id))
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evento não encontrado")

    payload = json.loads(event.payload or "{}")
    data_id = str((payload.get("data") or {}).get("id") or "")
    if not data_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Evento sem data.id para reprocessamento")

    mp_subscription = fetch_checkout_subscription(data_id)
    mp_subscription_id = str(mp_subscription.get("id") or data_id)
    subscription = db.scalar(select(Subscription).where(Subscription.mercadopago_subscription_id == mp_subscription_id))
    if subscription is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assinatura vinculada não encontrada")

    now = datetime.now(UTC)
    subscription.status = map_mp_status(str(mp_subscription.get("status")))
    subscription.last_event_at = now
    if subscription.status == SubscriptionStatus.PAST_DUE:
        subscription.grace_until = now + timedelta(days=settings.billing_grace_days)
    else:
        subscription.grace_until = None

    event.status = "processed"
    event.error_message = None
    event.reprocess_count += 1
    event.processed_at = now
    db.commit()

    return MessageResponse(message="Webhook reprocessado com idempotência")


@pro_router.get("/counterparties", response_model=CounterpartyListResponse)
def list_counterparties(db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> CounterpartyListResponse:
    assert_pro_mei_access(db, ctx.user)
    rows = db.scalars(
        select(Counterparty)
        .where(Counterparty.tenant_id == ctx.user.tenant_id, Counterparty.user_id == ctx.user.id)
        .order_by(Counterparty.created_at.desc())
    ).all()
    return CounterpartyListResponse(
        items=[
            CounterpartyItem(
                id=item.id,
                name=item.name,
                type=item.type,
                document=item.document,
                created_at=item.created_at,
            )
            for item in rows
        ]
    )


@pro_router.post("/counterparties", response_model=CounterpartyItem, status_code=status.HTTP_201_CREATED)
def create_counterparty(
    payload: CounterpartyCreateRequest,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> CounterpartyItem:
    assert_pro_mei_access(db, ctx.user, write=True)
    item = Counterparty(
        tenant_id=ctx.user.tenant_id,
        user_id=ctx.user.id,
        name=payload.name.strip(),
        type=payload.type,
        document=payload.document,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return CounterpartyItem(id=item.id, name=item.name, type=item.type, document=item.document, created_at=item.created_at)


@pro_router.get("/cost-centers", response_model=CostCenterListResponse)
def list_cost_centers(db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> CostCenterListResponse:
    assert_pro_mei_access(db, ctx.user)
    rows = db.scalars(
        select(CostCenter)
        .where(CostCenter.tenant_id == ctx.user.tenant_id, CostCenter.user_id == ctx.user.id)
        .order_by(CostCenter.created_at.desc())
    ).all()
    return CostCenterListResponse(
        items=[
            CostCenterItem(
                id=item.id,
                code=item.code,
                name=item.name,
                active=item.active,
                created_at=item.created_at,
            )
            for item in rows
        ]
    )


@pro_router.post("/cost-centers", response_model=CostCenterItem, status_code=status.HTTP_201_CREATED)
def create_cost_center(
    payload: CostCenterCreateRequest,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> CostCenterItem:
    assert_pro_mei_access(db, ctx.user, write=True)
    item = CostCenter(
        tenant_id=ctx.user.tenant_id,
        user_id=ctx.user.id,
        code=payload.code.strip(),
        name=payload.name.strip(),
        active=True,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return CostCenterItem(id=item.id, code=item.code, name=item.name, active=item.active, created_at=item.created_at)


@pro_router.patch("/transactions/{transaction_id}", response_model=MessageResponse)
def link_transaction_entities(
    transaction_id: UUID,
    payload: TransactionLinkRequest,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> MessageResponse:
    assert_pro_mei_access(db, ctx.user, write=True)
    tx = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.tenant_id == ctx.user.tenant_id,
            Transaction.user_id == ctx.user.id,
        )
    )
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lançamento não encontrado")

    tx.counterparty_id = payload.counterparty_id
    tx.cost_center_id = payload.cost_center_id
    db.commit()
    return MessageResponse(message="Vínculos atualizados")


@pro_router.get("/reports/counterparties", response_model=ProCounterpartyReportResponse)
def report_counterparties(db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> ProCounterpartyReportResponse:
    assert_pro_mei_access(db, ctx.user)
    rows = db.execute(
        select(
            Counterparty.id,
            Counterparty.name,
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .join(Transaction, Transaction.counterparty_id == Counterparty.id)
        .where(Counterparty.tenant_id == ctx.user.tenant_id, Counterparty.user_id == ctx.user.id)
        .group_by(Counterparty.id, Counterparty.name)
        .order_by(func.coalesce(func.sum(func.abs(Transaction.amount)), 0).desc())
    ).all()
    return ProCounterpartyReportResponse(
        items=[
            ProCounterpartyReportItem(counterparty_id=row[0], counterparty_name=row[1], entries=int(row[2] or 0), total=Decimal(str(row[3] or 0)))
            for row in rows
        ]
    )


@pro_router.get("/reports/cost-centers", response_model=ProCostCenterReportResponse)
def report_cost_centers(db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> ProCostCenterReportResponse:
    assert_pro_mei_access(db, ctx.user)
    rows = db.execute(
        select(
            CostCenter.id,
            CostCenter.code,
            CostCenter.name,
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .join(Transaction, Transaction.cost_center_id == CostCenter.id)
        .where(CostCenter.tenant_id == ctx.user.tenant_id, CostCenter.user_id == ctx.user.id)
        .group_by(CostCenter.id, CostCenter.code, CostCenter.name)
        .order_by(func.coalesce(func.sum(func.abs(Transaction.amount)), 0).desc())
    ).all()

    return ProCostCenterReportResponse(
        items=[
            ProCostCenterReportItem(
                cost_center_id=row[0],
                code=row[1],
                name=row[2],
                entries=int(row[3] or 0),
                total=Decimal(str(row[4] or 0)),
            )
            for row in rows
        ]
    )


@mei_router.get("/reports/monthly", response_model=MonthlyReportResponse)
def monthly_report(
    year: int,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> MonthlyReportResponse:
    assert_pro_mei_access(db, ctx.user)

    rows = db.execute(
        select(
            func.date_trunc("month", Transaction.date).label("month"),
            func.coalesce(func.sum(Transaction.amount).filter(Transaction.amount > 0), 0).label("total_in"),
            func.coalesce(func.sum(func.abs(Transaction.amount)).filter(Transaction.amount < 0), 0).label("total_out"),
        )
        .where(
            Transaction.tenant_id == ctx.user.tenant_id,
            Transaction.user_id == ctx.user.id,
            Transaction.date >= datetime(year, 1, 1, tzinfo=UTC),
            Transaction.date < datetime(year + 1, 1, 1, tzinfo=UTC),
        )
        .group_by(func.date_trunc("month", Transaction.date))
        .order_by(func.date_trunc("month", Transaction.date).asc())
    ).all()

    items = [
        MonthlyReportItem(
            month=row[0].strftime("%Y-%m"),
            total_in=Decimal(str(row[1] or 0)),
            total_out=Decimal(str(row[2] or 0)),
            net=Decimal(str((row[1] or 0))) - Decimal(str((row[2] or 0))),
            revenue=Decimal(str(row[1] or 0)),
        )
        for row in rows
    ]
    return MonthlyReportResponse(items=items)


@mei_router.get("/reports/export.csv")
def export_monthly_csv(
    year: int,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> StreamingResponse:
    report = monthly_report(year=year, db=db, ctx=ctx)
    buffer = StringIO()
    buffer.write("mes,entradas,saidas,liquido,faturamento\n")
    for item in report.items:
        buffer.write(f"{item.month},{item.total_in},{item.total_out},{item.net},{item.revenue}\n")

    payload = buffer.getvalue().encode("utf-8")
    return StreamingResponse(
        BytesIO(payload),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=mei-livro-caixa-{year}.csv"},
    )


@mei_router.get("/reports/export.pdf")
def export_monthly_pdf(
    year: int,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> Response:
    report = monthly_report(year=year, db=db, ctx=ctx)
    lines = [f"MEI Livro Caixa {year}", ""]
    for item in report.items:
        lines.append(f"{item.month} | entradas={item.total_in} | saidas={item.total_out} | liquido={item.net}")
    payload = "\n".join(lines).encode("utf-8")
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=mei-livro-caixa-{year}.pdf"},
    )
