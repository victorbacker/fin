import json
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import AuditLog


CRITICAL_ENDPOINTS = {
    ("POST", "/auth/register"): ("auth.register", "user"),
    ("POST", "/auth/login"): ("auth.login", "session"),
    ("POST", "/auth/logout"): ("auth.logout", "session"),
    ("GET", "/admin/overview"): ("admin.overview", "admin"),
}


def write_audit_log(
    db: Session,
    tenant_id: UUID,
    action: str,
    resource: str,
    payload: dict[str, str] | None = None,
    user_id: UUID | None = None,
) -> None:
    entry = AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        resource=resource,
        payload=json.dumps(payload or {}),
    )
    db.add(entry)
    db.commit()
