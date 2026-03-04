from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4
from uuid import UUID

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Category, CategoryType, RawTransactionType, Transaction, TransactionSource


def test_ledger_daily_totals_and_balances() -> None:
    client = TestClient(app)

    email = f"ledger-{uuid4().hex[:8]}@finapp.com"
    register_response = client.post(
        "/auth/register",
        json={"email": email, "password": "Pass123456!", "full_name": "Ledger Test"},
    )
    assert register_response.status_code == 201
    payload = register_response.json()
    token = payload["access_token"]
    tenant_id = UUID(payload["user"]["tenant_id"])
    user_id = UUID(payload["user"]["id"])

    with SessionLocal() as db:
        category = Category(
            tenant_id=tenant_id,
            user_id=user_id,
            name="Operacional",
            type=CategoryType.BOTH,
        )
        db.add(category)
        db.flush()

        db.add_all(
            [
                Transaction(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    date=datetime(2026, 3, 1, 10, 0, tzinfo=UTC),
                    description="Saldo inicial",
                    amount=Decimal("300.00"),
                    type=RawTransactionType.IN,
                    category_id=category.id,
                    account_id="acc-1",
                    bank_name="Banco Teste",
                    account_masked="***0001",
                    source=TransactionSource.MANUAL,
                ),
                Transaction(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    date=datetime(2026, 3, 2, 10, 0, tzinfo=UTC),
                    description="Recebimento",
                    amount=Decimal("100.00"),
                    type=RawTransactionType.IN,
                    category_id=category.id,
                    account_id="acc-1",
                    bank_name="Banco Teste",
                    account_masked="***0001",
                    source=TransactionSource.IMPORT,
                ),
                Transaction(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    date=datetime(2026, 3, 2, 12, 0, tzinfo=UTC),
                    description="Pagamento",
                    amount=Decimal("-40.00"),
                    type=RawTransactionType.OUT,
                    category_id=category.id,
                    account_id="acc-1",
                    bank_name="Banco Teste",
                    account_masked="***0001",
                    source=TransactionSource.IMPORT,
                ),
                Transaction(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    date=datetime(2026, 3, 3, 9, 0, tzinfo=UTC),
                    description="Tarifa",
                    amount=Decimal("-10.00"),
                    type=RawTransactionType.OUT,
                    category_id=category.id,
                    account_id="acc-1",
                    bank_name="Banco Teste",
                    account_masked="***0001",
                    source=TransactionSource.IMPORT,
                ),
            ]
        )
        db.commit()

    response = client.get(
        "/inbox/ledger/daily",
        headers={"Authorization": f"Bearer {token}"},
        params={"start_date": "2026-03-02", "end_date": "2026-03-03"},
    )

    assert response.status_code == 200
    data = response.json()["items"]
    assert len(data) == 2

    day_1 = data[0]
    assert day_1["previous_balance"] == "300.00"
    assert day_1["total_in"] == "100.00"
    assert day_1["total_out"] == "40.00"
    assert day_1["movement"] == "60.00"
    assert day_1["current_balance"] == "360.00"
    assert len(day_1["entries"]) == 2

    day_2 = data[1]
    assert day_2["previous_balance"] == "360.00"
    assert day_2["total_in"] == "0.00"
    assert day_2["total_out"] == "10.00"
    assert day_2["movement"] == "-10.00"
    assert day_2["current_balance"] == "350.00"
    assert len(day_2["entries"]) == 1
