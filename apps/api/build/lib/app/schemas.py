from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.models import RawTransactionStatus, RawTransactionType, Role, StatementImportStatus


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserSummary(BaseModel):
    id: UUID
    tenant_id: UUID
    email: EmailStr
    full_name: str
    role: Role


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class CurrentUserResponse(BaseModel):
    user: UserSummary


class MessageResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: str
    timestamp: datetime


class AdminOverviewResponse(BaseModel):
    users: int
    tenants: int
    active_sessions: int
    imports_pending: int


class PresignRequest(BaseModel):
    filename: str = Field(min_length=1)
    content_type: str = Field(default="application/octet-stream")


class PresignResponse(BaseModel):
    url: str
    key: str
    expires_in: int


class CreateImportRequest(BaseModel):
    s3_key: str
    file_hash: str = Field(min_length=8)
    bank_name: str | None = None
    account_masked: str | None = None
    method: str = Field(pattern="^(csv|ofx)$")


class StatementImportSummary(BaseModel):
    id: UUID
    tenant_id: UUID
    user_id: UUID
    status: StatementImportStatus
    bank_name: str | None
    account_masked: str | None
    period_start: datetime | None
    period_end: datetime | None
    s3_key: str
    file_hash: str
    logs: list[str]
    method: str
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class StatementImportListResponse(BaseModel):
    items: list[StatementImportSummary]


class RawTransactionItem(BaseModel):
    id: UUID
    import_id: UUID
    date: datetime
    description: str
    amount: Decimal
    type: RawTransactionType
    account_id: str | None
    bank_name: str | None
    account_masked: str | None
    normalized_description: str
    status: RawTransactionStatus


class RawTransactionListResponse(BaseModel):
    items: list[RawTransactionItem]


class UpdateRawTransactionRequest(BaseModel):
    description: str = Field(min_length=2)


class ReprocessResponse(BaseModel):
    message: str
    import_id: UUID
