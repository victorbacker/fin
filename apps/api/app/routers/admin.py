import json
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import AuthContext, require_roles
from app.models import (
    AuditLog,
    Role,
    SensitiveAccessGrant,
    Session as UserSession,
    StatementImport,
    StatementImportStatus,
    Subscription,
    SubscriptionEvent,
    SubscriptionStatus,
    SupportTicket,
    SupportTicketMessage,
    Tenant,
    TicketStatus,
    User,
)
from app.schemas import (
    AdminOverviewResponse,
    AdminSensitiveAccessRequest,
    AdminSensitiveAccessResponse,
    AdminSuspendUserRequest,
    AdminTicketUpdateRequest,
    AdminUserDetailResponse,
    AdminUserItem,
    AdminUserListResponse,
    AuditLogItem,
    AuditLogListResponse,
    MessageResponse,
    SupportMessageCreateRequest,
    SupportMessageItem,
    SupportMessageListResponse,
    SupportTicketItem,
    SupportTicketListResponse,
)

router = APIRouter(prefix="/admin", tags=["admin"])


def _mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    if not local or not domain:
        return "***"
    if len(local) <= 2:
        return f"{local[0]}***@{domain}" if len(local) == 2 else f"***@{domain}"
    return f"{local[:2]}***@{domain}"


def _can_view_sensitive(
    db: Session,
    tenant_id: UUID,
    actor_user_id: UUID,
    target_user_id: UUID,
    access_token: str | None,
) -> bool:
    if access_token is None:
        return False
    grant = db.scalar(
        select(SensitiveAccessGrant).where(
            SensitiveAccessGrant.tenant_id == tenant_id,
            SensitiveAccessGrant.admin_user_id == actor_user_id,
            SensitiveAccessGrant.target_user_id == target_user_id,
            SensitiveAccessGrant.token == access_token,
            SensitiveAccessGrant.expires_at > datetime.now(UTC),
        )
    )
    return grant is not None


@router.get("/overview", response_model=AdminOverviewResponse)
def overview(
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.BILLING, Role.SUPPORT, Role.OPS])),
) -> AdminOverviewResponse:
    tenant_id = ctx.user.tenant_id

    users_count = db.scalar(select(func.count(User.id)).where(User.tenant_id == tenant_id)) or 0
    tenants_count = db.scalar(select(func.count(Tenant.id)).where(Tenant.id == tenant_id)) or 0
    sessions_count = db.scalar(select(func.count(UserSession.id)).where(UserSession.tenant_id == tenant_id)) or 0
    imports_pending = (
        db.scalar(
            select(func.count(StatementImport.id)).where(
                StatementImport.tenant_id == tenant_id,
                StatementImport.status == StatementImportStatus.PROCESSING,
            )
        )
        or 0
    )
    imports_failed = (
        db.scalar(
            select(func.count(StatementImport.id)).where(
                StatementImport.tenant_id == tenant_id,
                StatementImport.status == StatementImportStatus.FAILED,
            )
        )
        or 0
    )
    tickets_open = (
        db.scalar(
            select(func.count(SupportTicket.id)).where(
                SupportTicket.tenant_id == tenant_id,
                SupportTicket.status.in_([TicketStatus.OPEN, TicketStatus.PENDING]),
            )
        )
        or 0
    )
    subscriptions_past_due = (
        db.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.tenant_id == tenant_id,
                Subscription.status.in_([SubscriptionStatus.PAST_DUE, SubscriptionStatus.CANCELED]),
            )
        )
        or 0
    )

    risk_alerts: list[str] = []
    if imports_failed > 0:
        risk_alerts.append(f"{imports_failed} importações com falha")
    if tickets_open > 0:
        risk_alerts.append(f"{tickets_open} tickets pendentes")
    if subscriptions_past_due > 0:
        risk_alerts.append(f"{subscriptions_past_due} assinaturas em risco")

    request.state.audit_event = {
        "tenant_id": tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.overview",
        "resource": "admin",
        "payload": {"tenant_id": str(tenant_id)},
    }

    return AdminOverviewResponse(
        users=users_count,
        tenants=tenants_count,
        active_sessions=sessions_count,
        imports_pending=imports_pending,
        imports_failed=imports_failed,
        tickets_open=tickets_open,
        subscriptions_past_due=subscriptions_past_due,
        risk_alerts=risk_alerts,
    )


@router.get("/users", response_model=AdminUserListResponse)
def list_users(
    request: Request,
    q: str | None = Query(default=None, min_length=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.SUPPORT, Role.OPS])),
) -> AdminUserListResponse:
    stmt = select(User).where(User.tenant_id == ctx.user.tenant_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.email.ilike(like), User.full_name.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.users.list",
        "resource": "users",
        "payload": {"q": q, "page": page, "page_size": page_size},
    }
    return AdminUserListResponse(
        items=[
            AdminUserItem(
                id=item.id,
                tenant_id=item.tenant_id,
                email_masked=_mask_email(item.email),
                full_name=item.full_name,
                role=item.role,
                is_suspended=item.is_suspended,
                created_at=item.created_at,
            )
            for item in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/users/{user_id}", response_model=AdminUserDetailResponse)
def user_detail(
    user_id: UUID,
    request: Request,
    access_token: str | None = Query(default=None),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.SUPPORT, Role.OPS])),
) -> AdminUserDetailResponse:
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == ctx.user.tenant_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")

    can_view = _can_view_sensitive(db, ctx.user.tenant_id, ctx.user.id, user.id, access_token)
    last_login = db.scalar(select(func.max(UserSession.created_at)).where(UserSession.user_id == user.id))

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.users.detail",
        "resource": "users",
        "payload": {"target_user_id": str(user.id), "sensitive_granted": can_view},
    }

    return AdminUserDetailResponse(
        id=user.id,
        tenant_id=user.tenant_id,
        email_masked=_mask_email(user.email),
        email=user.email if can_view else None,
        full_name=user.full_name,
        role=user.role,
        is_suspended=user.is_suspended,
        suspended_reason=user.suspended_reason,
        suspended_at=user.suspended_at,
        created_at=user.created_at,
        last_login_at=last_login,
    )


@router.post("/users/{user_id}/suspend", response_model=MessageResponse)
def suspend_user(
    user_id: UUID,
    payload: AdminSuspendUserRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.OPS])),
) -> MessageResponse:
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == ctx.user.tenant_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
    user.is_suspended = True
    user.suspended_reason = payload.reason
    user.suspended_at = datetime.now(UTC)
    db.add(user)
    db.commit()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.users.suspend",
        "resource": "users",
        "payload": {"target_user_id": str(user.id), "reason": payload.reason},
    }
    return MessageResponse(message="Usuário suspenso")


@router.post("/users/{user_id}/reactivate", response_model=MessageResponse)
def reactivate_user(
    user_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.OPS])),
) -> MessageResponse:
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == ctx.user.tenant_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
    user.is_suspended = False
    user.suspended_reason = None
    user.suspended_at = None
    db.add(user)
    db.commit()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.users.reactivate",
        "resource": "users",
        "payload": {"target_user_id": str(user.id)},
    }
    return MessageResponse(message="Usuário reativado")


@router.post("/users/sensitive-access", response_model=AdminSensitiveAccessResponse)
def grant_sensitive_access(
    payload: AdminSensitiveAccessRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.SUPPORT])),
) -> AdminSensitiveAccessResponse:
    target = db.scalar(select(User).where(User.id == payload.user_id, User.tenant_id == ctx.user.tenant_id))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
    expires_at = datetime.now(UTC) + timedelta(minutes=payload.minutes)
    grant = SensitiveAccessGrant(
        tenant_id=ctx.user.tenant_id,
        admin_user_id=ctx.user.id,
        target_user_id=target.id,
        token=secrets.token_urlsafe(24),
        reason=payload.reason,
        expires_at=expires_at,
    )
    db.add(grant)
    db.commit()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.users.sensitive_access",
        "resource": "users",
        "payload": {"target_user_id": str(target.id), "reason": payload.reason, "minutes": payload.minutes},
    }
    return AdminSensitiveAccessResponse(token=grant.token, expires_at=grant.expires_at)


@router.get("/subscriptions/failures")
def list_subscription_failures(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.BILLING, Role.OPS])),
) -> dict[str, list[dict[str, str | None]]]:
    items = db.scalars(
        select(SubscriptionEvent)
        .where(
            SubscriptionEvent.tenant_id == ctx.user.tenant_id,
            SubscriptionEvent.status.in_(["error", "failed"]),
        )
        .order_by(SubscriptionEvent.created_at.desc())
        .limit(limit)
    ).all()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.subscriptions.failures",
        "resource": "subscriptions",
        "payload": {"limit": limit},
    }
    return {
        "items": [
            {
                "id": str(item.id),
                "external_event_id": item.external_event_id,
                "event_type": item.event_type,
                "status": item.status,
                "error_message": item.error_message,
                "created_at": item.created_at.isoformat(),
            }
            for item in items
        ]
    }


@router.get("/support/tickets", response_model=SupportTicketListResponse)
def list_support_tickets(
    request: Request,
    status_filter: TicketStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.SUPPORT, Role.OPS])),
) -> SupportTicketListResponse:
    stmt = select(SupportTicket).where(SupportTicket.tenant_id == ctx.user.tenant_id)
    if status_filter is not None:
        stmt = stmt.where(SupportTicket.status == status_filter)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(SupportTicket.updated_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.support.list",
        "resource": "support",
        "payload": {"status": status_filter.value if status_filter else None, "page": page, "page_size": page_size},
    }
    return SupportTicketListResponse(
        items=[
            SupportTicketItem(
                id=item.id,
                tenant_id=item.tenant_id,
                user_id=item.user_id,
                assigned_admin_id=item.assigned_admin_id,
                status=item.status,
                subject=item.subject,
                latest_message=item.latest_message,
                created_at=item.created_at,
                updated_at=item.updated_at,
            )
            for item in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.patch("/support/tickets/{ticket_id}", response_model=MessageResponse)
def update_ticket(
    ticket_id: UUID,
    payload: AdminTicketUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.SUPPORT, Role.OPS])),
) -> MessageResponse:
    ticket = db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id, SupportTicket.tenant_id == ctx.user.tenant_id))
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket não encontrado")
    if payload.status is not None:
        ticket.status = payload.status
    if payload.assigned_admin_id is not None:
        assigned_admin = db.scalar(
            select(User).where(
                User.id == payload.assigned_admin_id,
                User.tenant_id == ctx.user.tenant_id,
                User.role.in_([Role.SUPER_ADMIN, Role.SUPPORT, Role.OPS]),
            )
        )
        if assigned_admin is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Admin responsável inválido")
        ticket.assigned_admin_id = payload.assigned_admin_id
    db.add(ticket)
    db.commit()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.support.update",
        "resource": "support",
        "payload": {
            "ticket_id": str(ticket.id),
            "status": payload.status.value if payload.status else None,
            "assigned_admin_id": str(payload.assigned_admin_id) if payload.assigned_admin_id else None,
        },
    }
    return MessageResponse(message="Ticket atualizado")


@router.get("/support/tickets/{ticket_id}/messages", response_model=SupportMessageListResponse)
def list_ticket_messages(
    ticket_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.SUPPORT, Role.OPS])),
) -> SupportMessageListResponse:
    ticket = db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id, SupportTicket.tenant_id == ctx.user.tenant_id))
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket não encontrado")
    rows = db.scalars(
        select(SupportTicketMessage)
        .where(SupportTicketMessage.ticket_id == ticket.id, SupportTicketMessage.tenant_id == ctx.user.tenant_id)
        .order_by(SupportTicketMessage.created_at.asc())
    ).all()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.support.messages.list",
        "resource": "support",
        "payload": {"ticket_id": str(ticket.id)},
    }
    return SupportMessageListResponse(
        items=[
            SupportMessageItem(
                id=item.id,
                ticket_id=item.ticket_id,
                author_user_id=item.author_user_id,
                author_role=item.author_role,
                message=item.message,
                internal_only=item.internal_only,
                created_at=item.created_at,
            )
            for item in rows
        ]
    )


@router.post("/support/tickets/{ticket_id}/messages", response_model=MessageResponse)
def reply_ticket(
    ticket_id: UUID,
    payload: SupportMessageCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.SUPPORT, Role.OPS])),
) -> MessageResponse:
    ticket = db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id, SupportTicket.tenant_id == ctx.user.tenant_id))
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket não encontrado")
    message = SupportTicketMessage(
        tenant_id=ctx.user.tenant_id,
        ticket_id=ticket.id,
        author_user_id=ctx.user.id,
        author_role=ctx.user.role,
        message=payload.message,
        internal_only=payload.internal_only,
    )
    ticket.latest_message = payload.message
    ticket.updated_at = datetime.now(UTC)
    if ticket.status == TicketStatus.OPEN:
        ticket.status = TicketStatus.PENDING
    db.add(message)
    db.add(ticket)
    db.commit()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.support.messages.create",
        "resource": "support",
        "payload": {"ticket_id": str(ticket.id), "internal_only": payload.internal_only},
    }
    return MessageResponse(message="Mensagem enviada")


@router.get("/audit", response_model=AuditLogListResponse)
def list_audit_logs(
    request: Request,
    action: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(require_roles([Role.SUPER_ADMIN, Role.OPS])),
) -> AuditLogListResponse:
    stmt = select(AuditLog).where(AuditLog.tenant_id == ctx.user.tenant_id)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    logs = db.scalars(stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "admin.audit.list",
        "resource": "audit",
        "payload": {"action_filter": action, "page": page, "page_size": page_size},
    }
    return AuditLogListResponse(
        items=[
            AuditLogItem(
                id=log.id,
                actor_user_id=log.user_id,
                tenant_id=log.tenant_id,
                route=log.resource,
                method="event",
                status_code=200,
                event_type=log.action,
                payload_json=(json.loads(log.payload or "{}") if (log.payload or "").strip().startswith(("{", "[")) else {}),
                created_at=log.created_at,
            )
            for log in logs
        ],
        page=page,
        page_size=page_size,
        total=total,
    )
