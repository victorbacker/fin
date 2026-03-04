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

SENSITIVE_KEYS = {"password", "token", "access_token", "refresh_token", "authorization", "secret"}


def _sanitize_payload(payload: dict[str, str] | None) -> dict[str, str]:
    raw = payload or {}
    sanitized: dict[str, str] = {}
    for key, value in raw.items():
        if key.lower() in SENSITIVE_KEYS:
            sanitized[key] = "***"
            continue
        text = str(value)
        sanitized[key] = text if len(text) <= 400 else f"{text[:400]}..."
    return sanitized


def write_audit_log(
    db: Session,
    tenant_id: UUID,
    action: str,
    resource: str,
    payload: dict[str, str] | None = None,
    user_id: UUID | None = None,
) -> None:
    payload_sanitized = _sanitize_payload(payload)
    entry = AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        resource=resource,
        payload=json.dumps(payload_sanitized),
    )
    db.add(entry)
    db.commit()
