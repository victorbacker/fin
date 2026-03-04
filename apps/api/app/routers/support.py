from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import AuthContext, current_auth_context
from app.models import Role, SupportTicket, SupportTicketMessage, TicketStatus
from app.schemas import (
    MessageResponse,
    SupportMessageCreateRequest,
    SupportMessageItem,
    SupportMessageListResponse,
    SupportTicketCreateRequest,
    SupportTicketItem,
    SupportTicketListResponse,
)

router = APIRouter(prefix="/support", tags=["support"])


@router.get("/tickets", response_model=SupportTicketListResponse)
def list_my_tickets(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> SupportTicketListResponse:
    stmt = select(SupportTicket).where(SupportTicket.tenant_id == ctx.user.tenant_id, SupportTicket.user_id == ctx.user.id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(SupportTicket.updated_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "support.tickets.list",
        "resource": "support",
        "payload": {"page": page, "page_size": page_size},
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


@router.post("/tickets", response_model=SupportTicketItem)
def create_ticket(
    payload: SupportTicketCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> SupportTicketItem:
    ticket = SupportTicket(
        tenant_id=ctx.user.tenant_id,
        user_id=ctx.user.id,
        status=TicketStatus.OPEN,
        subject=payload.subject,
        latest_message=payload.message,
    )
    db.add(ticket)
    db.flush()

    first_message = SupportTicketMessage(
        tenant_id=ctx.user.tenant_id,
        ticket_id=ticket.id,
        author_user_id=ctx.user.id,
        author_role=ctx.user.role,
        message=payload.message,
        internal_only=False,
    )
    db.add(first_message)
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "support.tickets.create",
        "resource": "support",
        "payload": {"ticket_id": str(ticket.id)},
    }

    return SupportTicketItem(
        id=ticket.id,
        tenant_id=ticket.tenant_id,
        user_id=ticket.user_id,
        assigned_admin_id=ticket.assigned_admin_id,
        status=ticket.status,
        subject=ticket.subject,
        latest_message=ticket.latest_message,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


@router.get("/tickets/{ticket_id}/messages", response_model=SupportMessageListResponse)
def list_ticket_messages(
    ticket_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> SupportMessageListResponse:
    ticket = db.scalar(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id,
            SupportTicket.tenant_id == ctx.user.tenant_id,
            SupportTicket.user_id == ctx.user.id,
        )
    )
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket não encontrado")

    stmt = select(SupportTicketMessage).where(
        SupportTicketMessage.ticket_id == ticket.id,
        SupportTicketMessage.tenant_id == ctx.user.tenant_id,
    )
    if ctx.user.role == Role.USER:
        stmt = stmt.where(SupportTicketMessage.internal_only.is_(False))
    rows = db.scalars(stmt.order_by(SupportTicketMessage.created_at.asc())).all()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "support.messages.list",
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


@router.post("/tickets/{ticket_id}/messages", response_model=MessageResponse)
def add_ticket_message(
    ticket_id: UUID,
    payload: SupportMessageCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(current_auth_context),
) -> MessageResponse:
    ticket = db.scalar(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id,
            SupportTicket.tenant_id == ctx.user.tenant_id,
            SupportTicket.user_id == ctx.user.id,
        )
    )
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket não encontrado")

    message = SupportTicketMessage(
        tenant_id=ctx.user.tenant_id,
        ticket_id=ticket.id,
        author_user_id=ctx.user.id,
        author_role=ctx.user.role,
        message=payload.message,
        internal_only=False,
    )
    ticket.latest_message = payload.message
    ticket.updated_at = datetime.now(UTC)
    if ticket.status in [TicketStatus.RESOLVED, TicketStatus.CLOSED]:
        ticket.status = TicketStatus.PENDING

    db.add(message)
    db.add(ticket)
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "support.messages.create",
        "resource": "support",
        "payload": {"ticket_id": str(ticket.id)},
    }

    return MessageResponse(message="Mensagem enviada")
