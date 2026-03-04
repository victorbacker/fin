import json
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import PlanCode, Rule, Subscription
from app.routers import billing as billing_router


def _register_user(client: TestClient) -> tuple[str, UUID, UUID]:
    email = f"billing-{uuid4().hex[:8]}@finapp.com"
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "Pass123456!", "full_name": "Billing Test"},
    )
    assert response.status_code == 201
    payload = response.json()
    return payload["access_token"], UUID(payload["user"]["tenant_id"]), UUID(payload["user"]["id"])


def test_webhook_mercadopago_idempotent() -> None:
    client = TestClient(app)
    token, tenant_id, user_id = _register_user(client)

    with SessionLocal() as db:
        subscription = db.query(Subscription).filter(Subscription.tenant_id == tenant_id).first()
        assert subscription is not None
        subscription.mercadopago_subscription_id = "sub_123"
        db.commit()

    original_fetch = billing_router.fetch_checkout_subscription

    def _fake_fetch(_data_id: str) -> dict[str, str]:
        return {
            "id": "sub_123",
            "status": "authorized",
            "external_reference": f"{tenant_id}|{user_id}|{PlanCode.BASIC.value}",
        }

    billing_router.fetch_checkout_subscription = _fake_fetch
    try:
        body = {"id": "evt_same", "type": "subscription_preapproval", "data": {"id": "sub_123"}}
        first = client.post(
            "/billing/webhook/mercadopago",
            content=json.dumps(body),
            headers={"content-type": "application/json"},
        )
        second = client.post(
            "/billing/webhook/mercadopago",
            content=json.dumps(body),
            headers={"content-type": "application/json"},
        )

        assert first.status_code == 200
        assert second.status_code == 200
        assert second.json()["message"].lower().startswith("evento já processado")

        overview = client.get("/billing/subscription", headers={"Authorization": f"Bearer {token}"})
        assert overview.status_code == 200
        assert overview.json()["subscription"]["status"] == "active"
    finally:
        billing_router.fetch_checkout_subscription = original_fetch


def test_basic_plan_enforces_rule_limit() -> None:
    client = TestClient(app)
    token, tenant_id, user_id = _register_user(client)

    with SessionLocal() as db:
        for idx in range(10):
            db.add(
                Rule(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    priority=idx + 1,
                    enabled=True,
                    conditions_json='{"type":"text_contains","value":"x"}',
                    action_json='{"set_category_id":"00000000-0000-0000-0000-000000000000"}',
                )
            )
        db.commit()

    response = client.post(
        "/rules",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "priority": 200,
            "enabled": True,
            "conditions_json": {"type": "text_contains", "value": "mercado"},
            "action_json": {"set_category_id": "00000000-0000-0000-0000-000000000000"},
        },
    )

    assert response.status_code == 403
    assert "Limite de regras" in response.json()["detail"]


def test_basic_plan_blocks_pro_mei_endpoint() -> None:
    client = TestClient(app)
    token, _, _ = _register_user(client)

    response = client.get("/pro/counterparties", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
    assert "Pro/MEI" in response.json()["detail"]
