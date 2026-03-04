from collections import defaultdict, deque
from datetime import UTC, datetime
from collections.abc import Callable, Awaitable
from time import monotonic

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.responses import Response
from sqlalchemy import select

from app.audit import write_audit_log
from app.config import settings
from app.database import SessionLocal
from app.models import Role, Tenant, User
from app.routers import admin, auth, billing, imports, rules, support
from app.schemas import HealthResponse
from app.security import hash_password

app = FastAPI(title="Fin API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ],
    allow_origin_regex=r"https://.*\.app\.github\.dev",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

REQUEST_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _rate_limit_key(request: Request) -> str | None:
    if request.url.path == "/auth/login" and request.method == "POST":
        return f"login:{request.client.host if request.client else 'unknown'}"
    if request.url.path.startswith("/admin"):
        return f"admin:{request.client.host if request.client else 'unknown'}"
    return None


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    key = _rate_limit_key(request)
    if key is not None:
        now = monotonic()
        window = 60.0
        limit = 40 if key.startswith("admin:") else 12
        bucket = REQUEST_BUCKETS[key]
        while bucket and (now - bucket[0]) > window:
            bucket.popleft()
        if len(bucket) >= limit:
            return JSONResponse(status_code=429, content={"detail": "Muitas requisições, tente novamente."})
        bucket.append(now)
    return await call_next(request)


@app.middleware("http")
async def audit_middleware(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    response = await call_next(request)
    event = getattr(request.state, "audit_event", None)
    if event and response.status_code < 500:
        db = SessionLocal()
        try:
            write_audit_log(
                db=db,
                tenant_id=event["tenant_id"],
                user_id=event.get("user_id"),
                action=event["action"],
                resource=event["resource"],
                payload=event.get("payload", {}),
            )
        finally:
            db.close()
    return response


@app.on_event("startup")
def bootstrap_admin() -> None:
    db = SessionLocal()
    try:
        existing = db.scalar(select(User).where(User.email == settings.admin_bootstrap_email.lower()))
        if existing is not None:
            return

        tenant = Tenant(name=settings.admin_bootstrap_tenant)
        db.add(tenant)
        db.flush()

        admin_user = User(
            tenant_id=tenant.id,
            email=settings.admin_bootstrap_email.lower(),
            password_hash=hash_password(settings.admin_bootstrap_password),
            full_name=settings.admin_bootstrap_name,
            role=Role.SUPER_ADMIN,
        )
        db.add(admin_user)
        db.commit()
    finally:
        db.close()


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", timestamp=datetime.now(UTC))


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(imports.router)
app.include_router(imports.inbox_router)
app.include_router(imports.admin_import_router)
app.include_router(rules.router)
app.include_router(rules.category_router)
app.include_router(billing.router)
app.include_router(billing.pro_router)
app.include_router(billing.mei_router)
app.include_router(billing.admin_router)
app.include_router(support.router)
