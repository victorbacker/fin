import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import AuthContext, current_auth_context
from app.models import Category, Rule
from app.schemas import (
    ApplyRulesResponse,
    CategoryCreateRequest,
    CategoryItem,
    CategoryListResponse,
    CategoryUpdateRequest,
    MessageResponse,
    RuleCreateRequest,
    RuleImpactResponse,
    RuleItem,
    RuleListResponse,
    RuleTestRequest,
    RuleUpdateRequest,
)
from app.services.rules_engine import apply_rules_to_pending, count_rule_impact, parse_json_object
from app.services.billing import assert_can_create_rule

router = APIRouter(prefix="/rules", tags=["rules"])
category_router = APIRouter(prefix="/categories", tags=["categories"])


def _category_to_item(value: Category) -> CategoryItem:
    return CategoryItem(id=value.id, name=value.name, type=value.type, created_at=value.created_at)


def _rule_to_item(value: Rule) -> RuleItem:
    return RuleItem(
        id=value.id,
        priority=value.priority,
        enabled=value.enabled,
        conditions_json=parse_json_object(value.conditions_json),
        action_json=parse_json_object(value.action_json),
        created_at=value.created_at,
        updated_at=value.updated_at,
    )


@category_router.get("", response_model=CategoryListResponse)
def list_categories(db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> CategoryListResponse:
    rows = db.scalars(
        select(Category)
        .where(Category.tenant_id == ctx.user.tenant_id, Category.user_id == ctx.user.id)
        .order_by(Category.created_at.desc())
    ).all()
    return CategoryListResponse(items=[_category_to_item(item) for item in rows])


@category_router.post("", response_model=CategoryItem, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> CategoryItem:
    item = Category(tenant_id=ctx.user.tenant_id, user_id=ctx.user.id, name=payload.name.strip(), type=payload.type)
    db.add(item)
    db.commit()
    db.refresh(item)

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "categories.create",
        "resource": "category",
        "payload": {"category_id": str(item.id)},
    }
    return _category_to_item(item)


@category_router.patch("/{category_id}", response_model=CategoryItem)
def update_category(
    category_id: UUID,
    payload: CategoryUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> CategoryItem:
    item = db.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.tenant_id == ctx.user.tenant_id,
            Category.user_id == ctx.user.id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoria não encontrada")

    if payload.name is not None:
        item.name = payload.name.strip()
    if payload.type is not None:
        item.type = payload.type

    db.commit()
    db.refresh(item)

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "categories.update",
        "resource": "category",
        "payload": {"category_id": str(item.id)},
    }
    return _category_to_item(item)


@category_router.delete("/{category_id}", response_model=MessageResponse)
def delete_category(
    category_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> MessageResponse:
    item = db.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.tenant_id == ctx.user.tenant_id,
            Category.user_id == ctx.user.id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoria não encontrada")

    db.delete(item)
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "categories.delete",
        "resource": "category",
        "payload": {"category_id": str(category_id)},
    }
    return MessageResponse(message="Categoria removida")


@router.get("", response_model=RuleListResponse)
def list_rules(db: Session = Depends(get_db), ctx: AuthContext = Depends(current_auth_context)) -> RuleListResponse:
    rows = db.scalars(
        select(Rule)
        .where(Rule.tenant_id == ctx.user.tenant_id, Rule.user_id == ctx.user.id)
        .order_by(Rule.priority.asc(), Rule.created_at.asc())
    ).all()
    return RuleListResponse(items=[_rule_to_item(row) for row in rows])


@router.post("", response_model=RuleItem, status_code=status.HTTP_201_CREATED)
def create_rule(
    payload: RuleCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> RuleItem:
    assert_can_create_rule(db, ctx.user)

    item = Rule(
        tenant_id=ctx.user.tenant_id,
        user_id=ctx.user.id,
        priority=payload.priority,
        enabled=payload.enabled,
        conditions_json=json.dumps(payload.conditions_json),
        action_json=json.dumps(payload.action_json),
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "rules.create",
        "resource": "rule",
        "payload": {"rule_id": str(item.id)},
    }
    return _rule_to_item(item)


@router.patch("/{rule_id}", response_model=RuleItem)
def update_rule(
    rule_id: UUID,
    payload: RuleUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> RuleItem:
    item = db.scalar(select(Rule).where(Rule.id == rule_id, Rule.tenant_id == ctx.user.tenant_id, Rule.user_id == ctx.user.id))
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Regra não encontrada")

    if payload.priority is not None:
        item.priority = payload.priority
    if payload.enabled is not None:
        item.enabled = payload.enabled
    if payload.conditions_json is not None:
        item.conditions_json = json.dumps(payload.conditions_json)
    if payload.action_json is not None:
        item.action_json = json.dumps(payload.action_json)

    db.commit()
    db.refresh(item)

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "rules.update",
        "resource": "rule",
        "payload": {"rule_id": str(item.id)},
    }
    return _rule_to_item(item)


@router.delete("/{rule_id}", response_model=MessageResponse)
def delete_rule(
    rule_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> MessageResponse:
    item = db.scalar(select(Rule).where(Rule.id == rule_id, Rule.tenant_id == ctx.user.tenant_id, Rule.user_id == ctx.user.id))
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Regra não encontrada")

    db.delete(item)
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "rules.delete",
        "resource": "rule",
        "payload": {"rule_id": str(rule_id)},
    }
    return MessageResponse(message="Regra removida")


@router.post("/test", response_model=RuleImpactResponse)
def test_rule_impact(
    payload: RuleTestRequest,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> RuleImpactResponse:
    affected_count = count_rule_impact(
        db,
        tenant_id=ctx.user.tenant_id,
        user_id=ctx.user.id,
        conditions_json=json.dumps(payload.conditions_json),
    )
    return RuleImpactResponse(affected_count=affected_count)


@router.post("/{rule_id}/test", response_model=RuleImpactResponse)
def test_saved_rule_impact(
    rule_id: UUID,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> RuleImpactResponse:
    item = db.scalar(select(Rule).where(Rule.id == rule_id, Rule.tenant_id == ctx.user.tenant_id, Rule.user_id == ctx.user.id))
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Regra não encontrada")

    affected_count = count_rule_impact(
        db,
        tenant_id=ctx.user.tenant_id,
        user_id=ctx.user.id,
        conditions_json=item.conditions_json,
    )
    return RuleImpactResponse(affected_count=affected_count)


@router.post("/apply-pending", response_model=ApplyRulesResponse)
def apply_pending_rules(
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> ApplyRulesResponse:
    result = apply_rules_to_pending(db, tenant_id=ctx.user.tenant_id, user_id=ctx.user.id)
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "rules.apply_pending",
        "resource": "rule",
        "payload": result,
    }
    return ApplyRulesResponse(**result)