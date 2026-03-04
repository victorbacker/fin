import json
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID
from uuid import uuid4

import boto3
import psycopg
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from worker.config import settings
from worker.parser import ParsedTransaction, parse_csv, parse_ofx


def _db_dsn() -> str:
    return settings.database_url.replace("+psycopg", "")


def _client_kwargs() -> dict[str, str]:
    kwargs: dict[str, str] = {"region_name": settings.aws_region}
    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
    if settings.aws_access_key_id:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
    if settings.aws_secret_access_key:
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    if settings.aws_session_token:
        kwargs["aws_session_token"] = settings.aws_session_token
    return kwargs


def s3_client() -> Any:
    return boto3.client("s3", config=Config(signature_version="s3v4"), **_client_kwargs())


def sqs_client() -> Any:
    return boto3.client("sqs", **_client_kwargs())


def process_import_job(payload: dict[str, str]) -> None:
    import_id = UUID(payload["import_id"])
    tenant_id = payload["tenant_id"]
    user_id = UUID(payload["user_id"])
    s3_key = payload["s3_key"]
    method = payload["method"].lower()

    metadata = _load_import_metadata(import_id)
    _append_log(import_id, "Worker iniciou processamento")

    try:
        body = _download_from_s3(s3_key)
    except Exception as exc:  # noqa: BLE001
        _fail_import(import_id, "Falha ao baixar arquivo do storage", f"download_s3_error: {exc}")
        return

    try:
        transactions = _parse_content(method, body, tenant_id, metadata["bank_name"], metadata["account_id"])
    except Exception as exc:  # noqa: BLE001
        _fail_import(import_id, "Arquivo inválido ou não suportado para leitura", f"parse_error: {exc}")
        return

    try:
        inserted = _persist_transactions(
            import_id,
            UUID(tenant_id),
            user_id,
            transactions,
            metadata["bank_name"],
            metadata["account_masked"],
        )
    except Exception as exc:  # noqa: BLE001
        _fail_import(import_id, "Falha ao salvar transações no banco", f"persist_error: {exc}")
        return

    _update_import_period(import_id, transactions)
    _complete_import(import_id, f"Importação concluída com {inserted} lançamento(s) novo(s)")


def _download_from_s3(s3_key: str) -> bytes:
    if not settings.s3_bucket:
        raise RuntimeError("S3_BUCKET não configurado")

    s3 = s3_client()
    try:
        response = s3.get_object(Bucket=settings.s3_bucket, Key=s3_key)
    except (ClientError, BotoCoreError) as exc:
        raise RuntimeError("erro ao buscar objeto no bucket") from exc

    return cast(bytes, response["Body"].read())


def _parse_content(
    method: str,
    content: bytes,
    tenant_id: str,
    bank_name: str | None,
    account_id: str | None,
) -> list[ParsedTransaction]:
    if method == "csv":
        return parse_csv(content, tenant_id, bank_name=bank_name, account_id=account_id)
    if method == "ofx":
        return parse_ofx(content, tenant_id, bank_name=bank_name, account_id=account_id)
    if method == "pdf":
        raise ValueError("PDF recebido. Este ambiente requer OCR/parser PDF habilitado para extrair transações.")
    raise ValueError(f"Método não suportado: {method}")


def _persist_transactions(
    import_id: UUID,
    tenant_id: UUID,
    user_id: UUID,
    rows: list[ParsedTransaction],
    fallback_bank_name: str | None,
    fallback_account_masked: str | None,
) -> int:
    inserted = 0
    with psycopg.connect(_db_dsn()) as conn:
        with conn.cursor() as cursor:
            for row in rows:
                cursor.execute(
                    """
                    INSERT INTO raw_transactions (
                        id,
                        tenant_id,
                        user_id,
                        import_id,
                        date,
                        description,
                        amount,
                        type,
                        account_id,
                        bank_name,
                        account_masked,
                        normalized_description,
                        dedup_key,
                        status
                    )
                    VALUES (
                        %(id)s,
                        %(tenant_id)s,
                        %(user_id)s,
                        %(import_id)s,
                        %(date)s,
                        %(description)s,
                        %(amount)s,
                        %(type)s,
                        %(account_id)s,
                        %(bank_name)s,
                        %(account_masked)s,
                        %(normalized_description)s,
                        %(dedup_key)s,
                        'PENDING'
                    )
                    ON CONFLICT (tenant_id, dedup_key) DO NOTHING
                    """,
                    {
                        "tenant_id": str(tenant_id),
                        "id": str(uuid4()),
                        "user_id": str(user_id),
                        "import_id": str(import_id),
                        "date": row.date,
                        "description": row.description,
                        "amount": row.amount,
                        "type": row.tx_type,
                        "account_id": row.account_id,
                        "bank_name": row.bank_name or fallback_bank_name,
                        "account_masked": row.account_masked or fallback_account_masked,
                        "normalized_description": row.normalized_description,
                        "dedup_key": row.dedup_key,
                    },
                )
                inserted += cursor.rowcount

            conn.commit()
    return inserted


def _load_import_metadata(import_id: UUID) -> dict[str, str | None]:
    with psycopg.connect(_db_dsn()) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT bank_name, account_masked
                  FROM statement_imports
                 WHERE id = %(id)s
                """,
                {"id": str(import_id)},
            )
            row = cursor.fetchone()
            if row is None:
                raise RuntimeError("importação não encontrada")
            return {
                "bank_name": row[0],
                "account_masked": row[1],
                "account_id": None,
            }


def _update_import_period(import_id: UUID, rows: list[ParsedTransaction]) -> None:
    if not rows:
        return
    dates = sorted(item.date for item in rows)
    with psycopg.connect(_db_dsn()) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE statement_imports
                   SET period_start = %(period_start)s,
                       period_end = %(period_end)s,
                       updated_at = NOW()
                 WHERE id = %(id)s
                """,
                {
                    "id": str(import_id),
                    "period_start": dates[0],
                    "period_end": dates[-1],
                },
            )
            conn.commit()


def _append_log(import_id: UUID, message: str) -> None:
    with psycopg.connect(_db_dsn()) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT logs FROM statement_imports WHERE id = %(id)s", {"id": str(import_id)})
            row = cursor.fetchone()
            logs = []
            if row and row[0]:
                try:
                    logs = json.loads(row[0])
                except json.JSONDecodeError:
                    logs = []
            logs.append(message)
            cursor.execute(
                """
                UPDATE statement_imports
                   SET logs = %(logs)s,
                       updated_at = NOW()
                 WHERE id = %(id)s
                """,
                {"id": str(import_id), "logs": json.dumps(logs)},
            )
            conn.commit()


def _fail_import(import_id: UUID, friendly_message: str, technical_reason: str) -> None:
    with psycopg.connect(_db_dsn()) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT logs FROM statement_imports WHERE id = %(id)s", {"id": str(import_id)})
            row = cursor.fetchone()
            logs = []
            if row and row[0]:
                try:
                    logs = json.loads(row[0])
                except json.JSONDecodeError:
                    logs = []
            logs.append(friendly_message)
            cursor.execute(
                """
                UPDATE statement_imports
                   SET status = 'FAILED',
                       logs = %(logs)s,
                       error_message = %(error)s,
                       finished_at = %(finished_at)s,
                       updated_at = NOW()
                 WHERE id = %(id)s
                """,
                {
                    "id": str(import_id),
                    "logs": json.dumps(logs),
                    "error": technical_reason,
                    "finished_at": datetime.now(UTC),
                },
            )
            conn.commit()


def _complete_import(import_id: UUID, message: str) -> None:
    with psycopg.connect(_db_dsn()) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT logs FROM statement_imports WHERE id = %(id)s", {"id": str(import_id)})
            row = cursor.fetchone()
            logs = []
            if row and row[0]:
                try:
                    logs = json.loads(row[0])
                except json.JSONDecodeError:
                    logs = []
            logs.append(message)
            cursor.execute(
                """
                UPDATE statement_imports
                   SET status = 'DONE',
                       logs = %(logs)s,
                       error_message = NULL,
                       finished_at = %(finished_at)s,
                       updated_at = NOW()
                 WHERE id = %(id)s
                """,
                {"id": str(import_id), "logs": json.dumps(logs), "finished_at": datetime.now(UTC)},
            )
            conn.commit()
