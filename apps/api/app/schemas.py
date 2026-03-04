from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.models import (
    CategoryType,
    CounterpartyType,
    PlanCode,
    RawTransactionStatus,
    RawTransactionType,
    Role,
    StatementImportStatus,
    SubscriptionStatus,
    TicketStatus,
    TransactionSource,
)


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
    is_suspended: bool = False


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class CurrentUserResponse(BaseModel):
    user: UserSummary


class UpdateProfileRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=8)
    new_password: str = Field(min_length=8)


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
    imports_failed: int = 0
    tickets_open: int = 0
    subscriptions_past_due: int = 0
    risk_alerts: list[str] = Field(default_factory=list)


class AdminUserItem(BaseModel):
    id: UUID
    tenant_id: UUID
    email_masked: str
    full_name: str
    role: Role
    is_suspended: bool
    created_at: datetime


class AdminUserDetailResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    email_masked: str
    email: EmailStr | None = None
    full_name: str
    role: Role
    is_suspended: bool
    suspended_reason: str | None = None
    suspended_at: datetime | None = None
    created_at: datetime
    last_login_at: datetime | None = None


class AdminUserListResponse(BaseModel):
    items: list[AdminUserItem]
    page: int = 1
    page_size: int = 20
    total: int = 0


class AdminSuspendUserRequest(BaseModel):
    reason: str = Field(min_length=6, max_length=500)


class AdminSensitiveAccessRequest(BaseModel):
    user_id: UUID
    reason: str = Field(min_length=6, max_length=500)
    minutes: int = Field(default=15, ge=5, le=120)


class AdminSensitiveAccessResponse(BaseModel):
    token: str
    expires_at: datetime


class SupportTicketItem(BaseModel):
    id: UUID
    tenant_id: UUID
    user_id: UUID
    assigned_admin_id: UUID | None
    status: TicketStatus
    subject: str
    latest_message: str | None
    created_at: datetime
    updated_at: datetime


class SupportTicketListResponse(BaseModel):
    items: list[SupportTicketItem]
    page: int = 1
    page_size: int = 30
    total: int = 0


class SupportTicketCreateRequest(BaseModel):
    subject: str = Field(min_length=4, max_length=180)
    message: str = Field(min_length=4, max_length=5000)


class SupportMessageItem(BaseModel):
    id: UUID
    ticket_id: UUID
    author_user_id: UUID
    author_role: Role
    message: str
    internal_only: bool
    created_at: datetime


class SupportMessageListResponse(BaseModel):
    items: list[SupportMessageItem]


class SupportMessageCreateRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    internal_only: bool = False


class AdminTicketUpdateRequest(BaseModel):
    status: TicketStatus | None = None
    assigned_admin_id: UUID | None = None


class AuditLogItem(BaseModel):
    id: UUID
    actor_user_id: UUID | None
    tenant_id: UUID | None
    route: str
    method: str
    status_code: int
    event_type: str | None
    payload_json: dict[str, Any] | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogItem]
    page: int = 1
    page_size: int = 50
    total: int = 0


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
    method: str = Field(pattern="^(csv|ofx|pdf)$")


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
    import_id: UUID | None
    date: datetime
    description: str
    amount: Decimal
    type: RawTransactionType
    account_id: str | None
    bank_name: str | None
    account_masked: str | None
    category_id: UUID | None
    category_name: str | None = None
    normalized_description: str
    status: RawTransactionStatus


class RawTransactionListResponse(BaseModel):
    items: list[RawTransactionItem]


class UpdateRawTransactionRequest(BaseModel):
    description: str = Field(min_length=2)


class ReprocessResponse(BaseModel):
    message: str
    import_id: UUID


class CategoryCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    type: CategoryType = CategoryType.BOTH


class CategoryUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    type: CategoryType | None = None


class CategoryItem(BaseModel):
    id: UUID
    name: str
    type: CategoryType
    created_at: datetime


class CategoryListResponse(BaseModel):
    items: list[CategoryItem]


class RuleCreateRequest(BaseModel):
    priority: int = Field(default=100, ge=1, le=10000)
    enabled: bool = True
    conditions_json: dict[str, Any]
    action_json: dict[str, Any]


class RuleUpdateRequest(BaseModel):
    priority: int | None = Field(default=None, ge=1, le=10000)
    enabled: bool | None = None
    conditions_json: dict[str, Any] | None = None
    action_json: dict[str, Any] | None = None


class RuleItem(BaseModel):
    id: UUID
    priority: int
    enabled: bool
    conditions_json: dict[str, Any]
    action_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class RuleListResponse(BaseModel):
    items: list[RuleItem]


class RuleTestRequest(BaseModel):
    conditions_json: dict[str, Any]


class RuleImpactResponse(BaseModel):
    affected_count: int


class ApplyRulesResponse(BaseModel):
    checked: int
    classified: int


class ClassifyRawTransactionRequest(BaseModel):
    category_id: UUID


class SaveClassifiedResponse(BaseModel):
    saved: int


class ManualTransactionRequest(BaseModel):
    date: datetime
    description: str = Field(min_length=2, max_length=512)
    amount: Decimal
    type: RawTransactionType
    category_id: UUID | None = None
    account_id: str | None = None
    bank_name: str | None = None
    account_masked: str | None = None


class TransactionItem(BaseModel):
    id: UUID
    date: datetime
    description: str
    amount: Decimal
    type: RawTransactionType
    category_id: UUID | None
    category_name: str | None = None
    account_id: str | None
    bank_name: str | None = None
    account_masked: str | None = None
    source: TransactionSource
    created_at: datetime


class TransactionListResponse(BaseModel):
    items: list[TransactionItem]


class LedgerDayItem(BaseModel):
    date: datetime
    bank_or_account: str | None = None
    previous_balance: Decimal
    total_in: Decimal
    total_out: Decimal
    movement: Decimal
    current_balance: Decimal
    entries: list[TransactionItem]


class LedgerDailyResponse(BaseModel):
    items: list[LedgerDayItem]


class InOutSummary(BaseModel):
    period_label: str
    total_in: Decimal
    total_out: Decimal


class BalancePoint(BaseModel):
    date: datetime
    balance: Decimal


class CategoryBreakdownItem(BaseModel):
    category_id: UUID | None = None
    category_name: str
    total: Decimal
    absolute_total: Decimal


class TopItem(BaseModel):
    label: str
    total: Decimal


class AnalyticsResponse(BaseModel):
    monthly: InOutSummary
    yearly: InOutSummary
    balance_evolution: list[BalancePoint]
    category_breakdown: list[CategoryBreakdownItem]
    top_expenses: list[TopItem]
    top_incomes: list[TopItem]


class PlanLimits(BaseModel):
    imports_per_month: int
    max_accounts: int
    max_rules: int
    pro_mei: bool


class UsageSnapshot(BaseModel):
    imports_this_month: int
    rules_count: int
    accounts_count: int


class PlanInfo(BaseModel):
    code: PlanCode
    name: str
    price_monthly: Decimal
    limits: PlanLimits


class PlanListResponse(BaseModel):
    items: list[PlanInfo]


class SubscriptionSummary(BaseModel):
    plan_code: PlanCode
    status: SubscriptionStatus
    mercadopago_subscription_id: str | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    grace_until: datetime | None = None
    history_access_until: datetime | None = None
    can_create_imports: bool
    limits: PlanLimits
    usage: UsageSnapshot


class BillingOverviewResponse(BaseModel):
    subscription: SubscriptionSummary
    plans: list[PlanInfo]


class BillingCheckoutRequest(BaseModel):
    plan_code: PlanCode


class BillingCheckoutResponse(BaseModel):
    checkout_url: str
    subscription: SubscriptionSummary


class BillingEventItem(BaseModel):
    id: UUID
    external_event_id: str
    event_type: str
    status: str
    error_message: str | None = None
    processed_at: datetime | None = None
    reprocess_count: int
    created_at: datetime


class BillingEventListResponse(BaseModel):
    items: list[BillingEventItem]


class CounterpartyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    type: CounterpartyType = CounterpartyType.BOTH
    document: str | None = Field(default=None, max_length=32)


class CounterpartyItem(BaseModel):
    id: UUID
    name: str
    type: CounterpartyType
    document: str | None
    created_at: datetime


class CounterpartyListResponse(BaseModel):
    items: list[CounterpartyItem]


class CostCenterCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=2, max_length=180)


class CostCenterItem(BaseModel):
    id: UUID
    code: str
    name: str
    active: bool
    created_at: datetime


class CostCenterListResponse(BaseModel):
    items: list[CostCenterItem]


class TransactionLinkRequest(BaseModel):
    counterparty_id: UUID | None = None
    cost_center_id: UUID | None = None


class MonthlyReportItem(BaseModel):
    month: str
    total_in: Decimal
    total_out: Decimal
    net: Decimal
    revenue: Decimal


class MonthlyReportResponse(BaseModel):
    items: list[MonthlyReportItem]


class ProCounterpartyReportItem(BaseModel):
    counterparty_id: UUID
    counterparty_name: str
    entries: int
    total: Decimal


class ProCounterpartyReportResponse(BaseModel):
    items: list[ProCounterpartyReportItem]


class ProCostCenterReportItem(BaseModel):
    cost_center_id: UUID
    code: str
    name: str
    entries: int
    total: Decimal


class ProCostCenterReportResponse(BaseModel):
    items: list[ProCostCenterReportItem]
