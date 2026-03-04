import json
import unicodedata
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, CategoryType, RawTransaction, RawTransactionStatus, Rule, RuleRun


def normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return " ".join(normalized.lower().split())


def parse_json_object(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    return {}


def evaluate_condition(raw: RawTransaction, condition: dict[str, Any]) -> bool:
    kind = str(condition.get("type", "")).strip().lower()
    if not kind:
        return False

    if kind in {"and", "or"}:
        children = condition.get("conditions")
        if not isinstance(children, list) or not children:
            return False
        results = [evaluate_condition(raw, child) for child in children if isinstance(child, dict)]
        if not results:
            return False
        return all(results) if kind == "and" else any(results)

    if kind == "text_contains":
        needle = normalize_text(str(condition.get("value", "")))
        return bool(needle) and needle in (raw.normalized_description or "")

    if kind == "bank_or_account":
        needle = normalize_text(str(condition.get("value", "")))
        if not needle:
            return False
        haystack = " ".join(
            normalize_text(part)
            for part in [raw.bank_name or "", raw.account_id or "", raw.account_masked or ""]
            if part
        )
        return needle in haystack

    if kind == "tx_type":
        expected = str(condition.get("value", "")).lower().strip()
        return expected in {"in", "out"} and expected == raw.type.value

    if kind == "amount_range":
        min_value = condition.get("min")
        max_value = condition.get("max")
        amount = Decimal(str(raw.amount))
        if min_value is not None and amount < Decimal(str(min_value)):
            return False
        if max_value is not None and amount > Decimal(str(max_value)):
            return False
        return min_value is not None or max_value is not None

    return False


def rule_matches(raw: RawTransaction, rule: Rule) -> bool:
    conditions = parse_json_object(rule.conditions_json)
    return evaluate_condition(raw, conditions)


def _is_category_compatible(raw: RawTransaction, category: Category) -> bool:
    if category.type == CategoryType.BOTH:
        return True
    if category.type == CategoryType.IN and raw.type.value == "in":
        return True
    if category.type == CategoryType.OUT and raw.type.value == "out":
        return True
    return False


def select_winning_rule(raw: RawTransaction, rules: list[Rule]) -> Rule | None:
    ordered = sorted(rules, key=lambda item: (item.priority, item.created_at, item.id))
    for rule in ordered:
        if rule_matches(raw, rule):
            return rule
    return None


def apply_rules_to_pending(db: Session, tenant_id: UUID, user_id: UUID, limit: int = 1000) -> dict[str, int]:
    rules = db.scalars(
        select(Rule)
        .where(Rule.tenant_id == tenant_id, Rule.user_id == user_id, Rule.enabled.is_(True))
        .order_by(Rule.priority.asc(), Rule.created_at.asc())
        .limit(500)
    ).all()
    if not rules:
        return {"checked": 0, "classified": 0}

    rows = db.scalars(
        select(RawTransaction)
        .where(
            RawTransaction.tenant_id == tenant_id,
            RawTransaction.user_id == user_id,
            RawTransaction.status == RawTransactionStatus.PENDING,
        )
        .order_by(RawTransaction.date.desc())
        .limit(limit)
    ).all()

    checked = 0
    classified = 0

    for row in rows:
        checked += 1
        winner = select_winning_rule(row, rules)
        if winner is None:
            continue

        action = parse_json_object(winner.action_json)
        category_id = action.get("set_category_id")
        if not category_id:
            continue

        category = db.scalar(
            select(Category).where(
                Category.id == UUID(str(category_id)),
                Category.tenant_id == tenant_id,
                Category.user_id == user_id,
            )
        )
        if category is None or not _is_category_compatible(row, category):
            continue

        row.category_id = category.id
        row.status = RawTransactionStatus.CLASSIFIED
        db.add(
            RuleRun(
                tenant_id=tenant_id,
                user_id=user_id,
                rule_id=winner.id,
                raw_transaction_id=row.id,
            )
        )
        classified += 1

    return {"checked": checked, "classified": classified}


def count_rule_impact(db: Session, tenant_id: UUID, user_id: UUID, conditions_json: str, limit: int = 1000) -> int:
    sample_rule = Rule(
        tenant_id=tenant_id,
        user_id=user_id,
        priority=1,
        enabled=True,
        conditions_json=conditions_json,
        action_json="{}",
    )

    rows = db.scalars(
        select(RawTransaction)
        .where(
            RawTransaction.tenant_id == tenant_id,
            RawTransaction.user_id == user_id,
            RawTransaction.status == RawTransactionStatus.PENDING,
        )
        .limit(limit)
    ).all()

    return sum(1 for row in rows if rule_matches(row, sample_rule))