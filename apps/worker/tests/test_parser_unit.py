from datetime import UTC, datetime
from decimal import Decimal

from worker.parser import build_dedup_key, normalize_description


def test_normalize_description() -> None:
    raw = "  PÁGAMENTO   Débito   Mercado  "
    assert normalize_description(raw) == "pagamento debito mercado"


def test_build_dedup_key_is_deterministic() -> None:
    value_a = build_dedup_key(
        tenant_id="tenant-1",
        tx_date=datetime(2026, 3, 4, tzinfo=UTC),
        amount=Decimal("10.25"),
        normalized_description="mercado",
        account_id="1234",
    )
    value_b = build_dedup_key(
        tenant_id="tenant-1",
        tx_date=datetime(2026, 3, 4, tzinfo=UTC),
        amount=Decimal("10.25"),
        normalized_description="mercado",
        account_id="1234",
    )
    assert value_a == value_b
