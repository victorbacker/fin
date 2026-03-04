from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Category, CategoryType, RawTransactionType, Transaction, TransactionSource


def test_analytics_real_aggregations() -> None:
    client = TestClient(app)

    email = f"analytics-{uuid4().hex[:8]}@finapp.com"
    register_response = client.post(
        "/auth/register",
        json={"email": email, "password": "Pass123456!", "full_name": "Analytics Test"},
    )
    assert register_response.status_code == 201
    payload = register_response.json()
    token = payload["access_token"]
    tenant_id = UUID(payload["user"]["tenant_id"])
    user_id = UUID(payload["user"]["id"])

    with SessionLocal() as db:
        income_category = Category(
            tenant_id=tenant_id,
            user_id=user_id,
            name="Receitas",
            type=CategoryType.IN,
        )
        expense_category = Category(
            tenant_id=tenant_id,
            user_id=user_id,
            name="Despesas",
            type=CategoryType.OUT,
        )
        db.add_all([income_category, expense_category])
        db.flush()

        db.add_all(
            [
                Transaction(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    date=datetime(2026, 3, 1, 10, 0, tzinfo=UTC),
                    description="Salário",
                    amount=Decimal("300.00"),
                    type=RawTransactionType.IN,
                    category_id=income_category.id,
                    account_id="acc-1",
                    bank_name="Banco Teste",
                    account_masked="***0001",
                    source=TransactionSource.MANUAL,
                ),
                Transaction(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    date=datetime(2026, 3, 2, 10, 0, tzinfo=UTC),
                    description="Mercado",
                    amount=Decimal("-40.00"),
                    type=RawTransactionType.OUT,
                    category_id=expense_category.id,
                    account_id="acc-1",
                    bank_name="Banco Teste",
                    account_masked="***0001",
                    source=TransactionSource.IMPORT,
                ),
                Transaction(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    date=datetime(2026, 3, 2, 12, 0, tzinfo=UTC),
                    description="PIX recebido",
                    amount=Decimal("100.00"),
                    type=RawTransactionType.IN,
                    category_id=income_category.id,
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
                    category_id=expense_category.id,
                    account_id="acc-1",
                    bank_name="Banco Teste",
                    account_masked="***0001",
                    source=TransactionSource.IMPORT,
                ),
                Transaction(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    date=datetime(2026, 3, 3, 11, 0, tzinfo=UTC),
                    description="Café",
                    amount=Decimal("-15.00"),
                    type=RawTransactionType.OUT,
                    category_id=expense_category.id,
                    account_id="acc-1",
                    bank_name="Banco Teste",
                    account_masked="***0001",
                    source=TransactionSource.IMPORT,
                ),
            ]
        )
        db.commit()

    response = client.get(
        "/inbox/analytics",
        headers={"Authorization": f"Bearer {token}"},
        params={
            "start_date": "2026-03-02",
            "end_date": "2026-03-03",
            "year": 2026,
            "month": 3,
            "top_limit": 2,
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert data["monthly"]["period_label"] == "03/2026"
    assert data["monthly"]["total_in"] == "400.00"
    assert data["monthly"]["total_out"] == "65.00"
    assert data["yearly"]["total_in"] == "400.00"
    assert data["yearly"]["total_out"] == "65.00"

    assert [item["balance"] for item in data["balance_evolution"]] == ["360.00", "335.00"]

    category_map = {item["category_name"]: item for item in data["category_breakdown"]}
    assert category_map["Receitas"]["total"] == "100.00"
    assert category_map["Receitas"]["absolute_total"] == "100.00"
    assert category_map["Despesas"]["total"] == "-65.00"
    assert category_map["Despesas"]["absolute_total"] == "65.00"

    assert len(data["top_expenses"]) == 2
    assert data["top_expenses"][0]["label"] == "Mercado"
    assert data["top_expenses"][0]["total"] == "40.00"

    assert len(data["top_incomes"]) == 1
    assert data["top_incomes"][0]["label"] == "PIX recebido"
    assert data["top_incomes"][0]["total"] == "100.00"
