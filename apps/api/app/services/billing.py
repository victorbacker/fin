import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib import error, request
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import PlanCode, Rule, StatementImport, Subscription, SubscriptionStatus, Transaction, User


PLAN_CATALOG: dict[PlanCode, dict[str, Any]] = {
    PlanCode.BASIC: {
        "name": "Básico",
        "price_monthly": Decimal("14.99"),
        "imports_per_month": 20,
        "max_accounts": 2,
        "max_rules": 10,
        "pro_mei": False,
    },
    PlanCode.PRO_MEI: {
        "name": "Pro/MEI",
        "price_monthly": Decimal("34.99"),
        "imports_per_month": 200,
        "max_accounts": 20,
        "max_rules": 200,
        "pro_mei": True,
    },
}


def plan_limits(plan_code: PlanCode) -> dict[str, Any]:
    return PLAN_CATALOG[plan_code]


def _month_bounds(now: datetime) -> tuple[datetime, datetime]:
    start = datetime(now.year, now.month, 1, tzinfo=UTC)
    if now.month == 12:
        end = datetime(now.year + 1, 1, 1, tzinfo=UTC)
    else:
        end = datetime(now.year, now.month + 1, 1, tzinfo=UTC)
    return start, end


def get_or_create_subscription(db: Session, tenant_id: UUID, user_id: UUID) -> Subscription:
    item = db.scalar(select(Subscription).where(Subscription.tenant_id == tenant_id))
    if item is not None:
        return item

    now = datetime.now(UTC)
    item = Subscription(
        tenant_id=tenant_id,
        user_id=user_id,
        plan_code=PlanCode.BASIC,
        status=SubscriptionStatus.ACTIVE,
        current_period_start=now,
        current_period_end=now + timedelta(days=30),
    )
    db.add(item)
    db.flush()
    return item


def usage_snapshot(db: Session, tenant_id: UUID, user_id: UUID) -> dict[str, int]:
    now = datetime.now(UTC)
    month_start, month_end = _month_bounds(now)

    imports_this_month = (
        db.scalar(
            select(func.count(StatementImport.id)).where(
                StatementImport.tenant_id == tenant_id,
                StatementImport.user_id == user_id,
                StatementImport.created_at >= month_start,
                StatementImport.created_at < month_end,
            )
        )
        or 0
    )

    rules_count = (
        db.scalar(
            select(func.count(Rule.id)).where(
                Rule.tenant_id == tenant_id,
                Rule.user_id == user_id,
            )
        )
        or 0
    )

    accounts_count = (
        db.scalar(
            select(
                func.count(
                    distinct(
                        func.coalesce(
                            Transaction.account_id,
                            Transaction.account_masked,
                            Transaction.bank_name,
                        )
                    )
                )
            ).where(
                Transaction.tenant_id == tenant_id,
                Transaction.user_id == user_id,
                func.coalesce(Transaction.account_id, Transaction.account_masked, Transaction.bank_name).is_not(None),
            )
        )
        or 0
    )

    return {
        "imports_this_month": int(imports_this_month),
        "rules_count": int(rules_count),
        "accounts_count": int(accounts_count),
    }


def assert_subscription_allows_write(subscription: Subscription, action: str) -> None:
    if subscription.status == SubscriptionStatus.CANCELED:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Assinatura cancelada: reative o plano para continuar.",
        )

    if subscription.status == SubscriptionStatus.PAST_DUE:
        grace = subscription.grace_until
        grace_text = grace.isoformat() if grace else "indefinido"
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Assinatura inadimplente: '{action}' bloqueado. "
                f"Consulta de histórico permanece disponível até {grace_text}."
            ),
        )


def assert_can_create_import(db: Session, user: User) -> None:
    subscription = get_or_create_subscription(db, tenant_id=user.tenant_id, user_id=user.id)
    assert_subscription_allows_write(subscription, "novas importações")

    limits = plan_limits(subscription.plan_code)
    usage = usage_snapshot(db, tenant_id=user.tenant_id, user_id=user.id)
    if usage["imports_this_month"] >= int(limits["imports_per_month"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Limite do plano atingido: {limits['imports_per_month']} importações/mês "
                f"no plano {limits['name']}."
            ),
        )


def assert_can_create_rule(db: Session, user: User) -> None:
    subscription = get_or_create_subscription(db, tenant_id=user.tenant_id, user_id=user.id)
    assert_subscription_allows_write(subscription, "criar regras")

    limits = plan_limits(subscription.plan_code)
    usage = usage_snapshot(db, tenant_id=user.tenant_id, user_id=user.id)
    if usage["rules_count"] >= int(limits["max_rules"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Limite de regras atingido ({limits['max_rules']}) para o plano {limits['name']}.",
        )


def assert_pro_mei_access(db: Session, user: User, write: bool = False) -> Subscription:
    subscription = get_or_create_subscription(db, tenant_id=user.tenant_id, user_id=user.id)
    if plan_limits(subscription.plan_code)["pro_mei"] is not True:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Recurso disponível apenas no plano Pro/MEI")
    if write:
        assert_subscription_allows_write(subscription, "alterações de recursos Pro/MEI")
    return subscription


def webhook_signature_valid(raw_body: bytes, signature_header: str | None) -> bool:
    if not settings.mercado_pago_webhook_secret:
        return True
    if not signature_header:
        return False

    expected = hmac.new(
        settings.mercado_pago_webhook_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    normalized = signature_header.strip().lower()
    if normalized.startswith("sha256="):
        received = normalized.split("sha256=", 1)[1]
    else:
        received = normalized

    return hmac.compare_digest(expected, received)


def _mp_request(path: str, payload: dict[str, Any] | None = None, method: str = "GET") -> dict[str, Any]:
    if not settings.mercado_pago_access_token:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Mercado Pago não configurado")

    url = f"{settings.mercado_pago_base_url.rstrip('/')}{path}"
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = request.Request(
        url=url,
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {settings.mercado_pago_access_token}",
            "Content-Type": "application/json",
        },
    )

    try:
        with request.urlopen(req, timeout=20) as response:
            content = response.read().decode("utf-8")
            return json.loads(content) if content else {}
    except error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="ignore")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Mercado Pago HTTPError: {details}") from exc
    except error.URLError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Falha de conexão com Mercado Pago") from exc


def create_checkout_subscription(
    *,
    plan_code: PlanCode,
    user: User,
    callback_url: str,
) -> dict[str, Any]:
    plan = plan_limits(plan_code)
    payload = {
        "reason": f"Fin SaaS - {plan['name']}",
        "external_reference": f"{user.tenant_id}|{user.id}|{plan_code.value}",
        "payer_email": user.email,
        "auto_recurring": {
            "frequency": 1,
            "frequency_type": "months",
            "transaction_amount": float(plan["price_monthly"]),
            "currency_id": "BRL",
        },
        "back_url": callback_url,
        "status": "pending",
    }
    return _mp_request("/preapproval", payload=payload, method="POST")


def fetch_checkout_subscription(mp_subscription_id: str) -> dict[str, Any]:
    return _mp_request(f"/preapproval/{mp_subscription_id}", method="GET")


def map_mp_status(value: str | None) -> SubscriptionStatus:
    text = (value or "").lower()
    if text in {"authorized", "active"}:
        return SubscriptionStatus.ACTIVE
    if text in {"paused", "pending"}:
        return SubscriptionStatus.PENDING
    if text in {"cancelled", "cancelled_by_user"}:
        return SubscriptionStatus.CANCELED
    if text in {"payment_required", "past_due"}:
        return SubscriptionStatus.PAST_DUE
    return SubscriptionStatus.PENDING
