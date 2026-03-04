from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from app.models import RawTransaction, RawTransactionType, Rule
from app.services.rules_engine import evaluate_condition, rule_matches, select_winning_rule


def make_raw(**overrides: object) -> RawTransaction:
    base = {
        "id": uuid4(),
        "tenant_id": uuid4(),
        "user_id": uuid4(),
        "import_id": None,
        "date": datetime(2026, 3, 4, tzinfo=UTC),
        "description": "Mercado Bairro",
        "amount": Decimal("125.90"),
        "type": RawTransactionType.OUT,
        "account_id": "12345",
        "bank_name": "Banco X",
        "account_masked": "***2345",
        "normalized_description": "mercado bairro",
        "dedup_key": "dedup",
    }
    base.update(overrides)
    return RawTransaction(**base)


def make_rule(priority: int, conditions_json: str, created_at: datetime) -> Rule:
    return Rule(
        id=uuid4(),
        tenant_id=uuid4(),
        user_id=uuid4(),
        priority=priority,
        enabled=True,
        conditions_json=conditions_json,
        action_json="{}",
        created_at=created_at,
        updated_at=created_at,
    )


def test_evaluate_condition_and_or() -> None:
    raw = make_raw()

    condition_and = {
        "type": "and",
        "conditions": [
            {"type": "text_contains", "value": "mercado"},
            {"type": "tx_type", "value": "out"},
        ],
    }
    assert evaluate_condition(raw, condition_and) is True

    condition_or = {
        "type": "or",
        "conditions": [
            {"type": "text_contains", "value": "salario"},
            {"type": "tx_type", "value": "out"},
        ],
    }
    assert evaluate_condition(raw, condition_or) is True


def test_amount_range_and_bank_account_conditions() -> None:
    raw = make_raw()

    assert evaluate_condition(raw, {"type": "amount_range", "min": "100", "max": "150"}) is True
    assert evaluate_condition(raw, {"type": "amount_range", "min": "126"}) is False
    assert evaluate_condition(raw, {"type": "bank_or_account", "value": "banco x"}) is True
    assert evaluate_condition(raw, {"type": "bank_or_account", "value": "9999"}) is False


def test_select_winning_rule_uses_priority_then_created_at() -> None:
    raw = make_raw()
    now = datetime(2026, 3, 4, tzinfo=UTC)

    high_priority = make_rule(
        priority=1,
        conditions_json='{"type": "text_contains", "value": "mercado"}',
        created_at=now,
    )
    low_priority = make_rule(
        priority=10,
        conditions_json='{"type": "text_contains", "value": "mercado"}',
        created_at=now,
    )

    winner = select_winning_rule(raw, [low_priority, high_priority])
    assert winner is not None
    assert winner.id == high_priority.id

    first_created = make_rule(
        priority=5,
        conditions_json='{"type": "text_contains", "value": "mercado"}',
        created_at=datetime(2026, 3, 1, tzinfo=UTC),
    )
    later_created = make_rule(
        priority=5,
        conditions_json='{"type": "text_contains", "value": "mercado"}',
        created_at=datetime(2026, 3, 2, tzinfo=UTC),
    )

    winner_same_priority = select_winning_rule(raw, [later_created, first_created])
    assert winner_same_priority is not None
    assert winner_same_priority.id == first_created.id


def test_rule_matches_false_when_condition_invalid() -> None:
    raw = make_raw()
    rule = make_rule(priority=1, conditions_json='{"type": "unknown"}', created_at=datetime(2026, 3, 4, tzinfo=UTC))
    assert rule_matches(raw, rule) is False
