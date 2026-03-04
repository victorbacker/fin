from collections.abc import Iterable
from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Role, Session as UserSession, User
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


class AuthContext:
    def __init__(self, user: User, token_jti: str):
        self.user = user
        self.token_jti = token_jti



def current_auth_context(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> AuthContext:
    try:
        payload = decode_access_token(token)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido") from exc

    user = db.scalar(
        select(User).where(User.id == UUID(payload["sub"]), User.tenant_id == UUID(payload["tenant_id"]))
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário não encontrado")
    if user.is_suspended:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário suspenso")

    active_session = db.scalar(
        select(UserSession).where(UserSession.token_jti == payload["jti"], UserSession.user_id == user.id)
    )
    if active_session is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão encerrada")

    return AuthContext(user=user, token_jti=payload["jti"])


def require_roles(roles: Iterable[Role]) -> Callable[[AuthContext], AuthContext]:
    allowed = set(roles)

    def checker(ctx: AuthContext = Depends(current_auth_context)) -> AuthContext:
        if ctx.user.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado")
        return ctx

    return checker
