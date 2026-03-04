import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import AuthContext, current_auth_context
from app.models import Session as UserSession
from app.models import Tenant, User
from app.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    CurrentUserResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UpdateProfileRequest,
    UserSummary,
)
from app.security import build_access_token, hash_password, verify_password
from app.services.billing import get_or_create_subscription

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email já cadastrado")

    tenant = Tenant(name=f"Tenant {payload.full_name}")
    db.add(tenant)
    db.flush()

    user = User(
        tenant_id=tenant.id,
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    db.flush()

    token_jti = uuid.uuid4().hex
    token = build_access_token(subject=str(user.id), tenant_id=str(user.tenant_id), role=user.role.value, jti=token_jti)

    db.add(UserSession(tenant_id=user.tenant_id, user_id=user.id, token_jti=token_jti))
    get_or_create_subscription(db, tenant_id=user.tenant_id, user_id=user.id)
    db.commit()

    request.state.audit_event = {
        "tenant_id": user.tenant_id,
        "user_id": user.id,
        "action": "auth.register",
        "resource": "user",
        "payload": {"email": user.email},
    }

    return AuthResponse(
        access_token=token,
        user=UserSummary(
            id=user.id,
            tenant_id=user.tenant_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
        ),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais inválidas")
    if user.is_suspended:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário suspenso")

    token_jti = uuid.uuid4().hex
    token = build_access_token(subject=str(user.id), tenant_id=str(user.tenant_id), role=user.role.value, jti=token_jti)

    db.add(UserSession(tenant_id=user.tenant_id, user_id=user.id, token_jti=token_jti))
    db.commit()

    request.state.audit_event = {
        "tenant_id": user.tenant_id,
        "user_id": user.id,
        "action": "auth.login",
        "resource": "session",
        "payload": {"jti": token_jti},
    }

    return AuthResponse(
        access_token=token,
        user=UserSummary(
            id=user.id,
            tenant_id=user.tenant_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_suspended=user.is_suspended,
        ),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(request: Request, ctx: AuthContext = Depends(current_auth_context), db: Session = Depends(get_db)) -> MessageResponse:
    db.execute(delete(UserSession).where(UserSession.token_jti == ctx.token_jti, UserSession.user_id == ctx.user.id))
    db.commit()

    request.state.audit_event = {
        "tenant_id": ctx.user.tenant_id,
        "user_id": ctx.user.id,
        "action": "auth.logout",
        "resource": "session",
        "payload": {"path": request.url.path},
    }
    return MessageResponse(message="Sessão encerrada")


@router.get("/me", response_model=CurrentUserResponse)
def me(ctx: AuthContext = Depends(current_auth_context)) -> CurrentUserResponse:
    return CurrentUserResponse(
        user=UserSummary(
            id=ctx.user.id,
            tenant_id=ctx.user.tenant_id,
            email=ctx.user.email,
            full_name=ctx.user.full_name,
            role=ctx.user.role,
            is_suspended=ctx.user.is_suspended,
        )
    )


@router.patch("/me", response_model=CurrentUserResponse)
def update_me(
    payload: UpdateProfileRequest,
    request: Request,
    ctx: AuthContext = Depends(current_auth_context),
    db: Session = Depends(get_db),
) -> CurrentUserResponse:
    email_lower = payload.email.lower()
    duplicated = db.scalar(
        select(User).where(User.email == email_lower, User.id != ctx.user.id)
    )
    if duplicated is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email já está em uso")

    user = db.scalar(select(User).where(User.id == ctx.user.id, User.tenant_id == ctx.user.tenant_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")

    user.full_name = payload.full_name.strip()
    user.email = email_lower
    db.commit()
    db.refresh(user)

    request.state.audit_event = {
        "tenant_id": user.tenant_id,
        "user_id": user.id,
        "action": "auth.profile.update",
        "resource": "user",
        "payload": {"email": user.email},
    }

    return CurrentUserResponse(
        user=UserSummary(
            id=user.id,
            tenant_id=user.tenant_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_suspended=user.is_suspended,
        )
    )


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    ctx: AuthContext = Depends(current_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    user = db.scalar(select(User).where(User.id == ctx.user.id, User.tenant_id == ctx.user.tenant_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")

    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Senha atual inválida")

    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A nova senha deve ser diferente da atual")

    user.password_hash = hash_password(payload.new_password)
    db.commit()

    request.state.audit_event = {
        "tenant_id": user.tenant_id,
        "user_id": user.id,
        "action": "auth.password.change",
        "resource": "user",
        "payload": {"path": request.url.path},
    }

    return MessageResponse(message="Senha atualizada com sucesso")
