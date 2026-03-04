export type Role = "USER" | "SUPER_ADMIN" | "BILLING" | "SUPPORT" | "OPS";
export type StatementImportStatus = "PROCESSING" | "DONE" | "FAILED";
export type RawTransactionType = "in" | "out";
export type RawTransactionStatus = "PENDING" | "CLASSIFIED" | "SAVED";
export type CategoryType = "in" | "out" | "both";
export type TransactionSource = "import" | "manual";
export type PlanCode = "basic" | "pro_mei";
export type SubscriptionStatus = "active" | "pending" | "canceled" | "past_due";
export type CounterpartyType = "client" | "supplier" | "both";
export type TicketStatus = "open" | "pending" | "resolved" | "closed";

export interface HealthResponse {
  status: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface UserSummary {
  id: string;
  tenant_id: string;
  email: string;
  full_name: string;
  role: Role;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  user: UserSummary;
}

export interface CurrentUserResponse {
  user: UserSummary;
}

export interface UpdateProfileRequest {
  full_name: string;
  email: string;
}

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface MessageResponse {
  message: string;
}

export interface AdminOverviewResponse {
  users: number;
  tenants: number;
  active_sessions: number;
  imports_pending: number;
}

export interface PresignRequest {
  filename: string;
  content_type?: string;
}

export interface PresignResponse {
  url: string;
  key: string;
  expires_in: number;
}

export interface CreateImportRequest {
  s3_key: string;
  file_hash: string;
  bank_name?: string;
  account_masked?: string;
  method: "csv" | "ofx" | "pdf";
}

export interface StatementImportSummary {
  id: string;
  tenant_id: string;
  user_id: string;
  status: StatementImportStatus;
  bank_name?: string;
  account_masked?: string;
  period_start?: string;
  period_end?: string;
  s3_key: string;
  file_hash: string;
  logs: string[];
  method: string;
  error_message?: string;
  created_at: string;
  updated_at: string;
  started_at?: string;
  finished_at?: string;
}

export interface StatementImportListResponse {
  items: StatementImportSummary[];
}

export interface RawTransactionItem {
  id: string;
  import_id?: string;
  date: string;
  description: string;
  amount: string;
  type: RawTransactionType;
  account_id?: string;
  bank_name?: string;
  account_masked?: string;
  category_id?: string;
  category_name?: string;
  normalized_description: string;
  status: RawTransactionStatus;
}

export interface RawTransactionListResponse {
  items: RawTransactionItem[];
}

export interface UpdateRawTransactionRequest {
  description: string;
}

export interface ReprocessResponse {
  message: string;
  import_id: string;
}

export interface CategoryCreateRequest {
  name: string;
  type: CategoryType;
}

export interface CategoryUpdateRequest {
  name?: string;
  type?: CategoryType;
}

export interface CategoryItem {
  id: string;
  name: string;
  type: CategoryType;
  created_at: string;
}

export interface CategoryListResponse {
  items: CategoryItem[];
}

export interface RuleCreateRequest {
  priority: number;
  enabled: boolean;
  conditions_json: Record<string, unknown>;
  action_json: Record<string, unknown>;
}

export interface RuleUpdateRequest {
  priority?: number;
  enabled?: boolean;
  conditions_json?: Record<string, unknown>;
  action_json?: Record<string, unknown>;
}

export interface RuleItem {
  id: string;
  priority: number;
  enabled: boolean;
  conditions_json: Record<string, unknown>;
  action_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface RuleListResponse {
  items: RuleItem[];
}

export interface RuleTestRequest {
  conditions_json: Record<string, unknown>;
}

export interface RuleImpactResponse {
  affected_count: number;
}

export interface ApplyRulesResponse {
  checked: number;
  classified: number;
}

export interface ClassifyRawTransactionRequest {
  category_id: string;
}

export interface SaveClassifiedResponse {
  saved: number;
}

export interface ManualTransactionRequest {
  date: string;
  description: string;
  amount: string;
  type: RawTransactionType;
  category_id?: string;
  account_id?: string;
  bank_name?: string;
  account_masked?: string;
}

export interface TransactionItem {
  id: string;
  date: string;
  description: string;
  amount: string;
  type: RawTransactionType;
  category_id?: string;
  category_name?: string;
  account_id?: string;
  bank_name?: string;
  account_masked?: string;
  source: TransactionSource;
  created_at: string;
}

export interface TransactionListResponse {
  items: TransactionItem[];
}

export interface LedgerDayItem {
  date: string;
  bank_or_account?: string;
  previous_balance: string;
  total_in: string;
  total_out: string;
  movement: string;
  current_balance: string;
  entries: TransactionItem[];
}

export interface LedgerDailyResponse {
  items: LedgerDayItem[];
}

export interface InOutSummary {
  period_label: string;
  total_in: string;
  total_out: string;
}

export interface BalancePoint {
  date: string;
  balance: string;
}

export interface CategoryBreakdownItem {
  category_id?: string;
  category_name: string;
  total: string;
  absolute_total: string;
}

export interface TopItem {
  label: string;
  total: string;
}

export interface AnalyticsResponse {
  monthly: InOutSummary;
  yearly: InOutSummary;
  balance_evolution: BalancePoint[];
  category_breakdown: CategoryBreakdownItem[];
  top_expenses: TopItem[];
  top_incomes: TopItem[];
}

export interface PlanLimits {
  imports_per_month: number;
  max_accounts: number;
  max_rules: number;
  pro_mei: boolean;
}

export interface UsageSnapshot {
  imports_this_month: number;
  rules_count: number;
  accounts_count: number;
}

export interface PlanInfo {
  code: PlanCode;
  name: string;
  price_monthly: string;
  limits: PlanLimits;
}

export interface PlanListResponse {
  items: PlanInfo[];
}

export interface SubscriptionSummary {
  plan_code: PlanCode;
  status: SubscriptionStatus;
  mercadopago_subscription_id?: string;
  current_period_start?: string;
  current_period_end?: string;
  grace_until?: string;
  history_access_until?: string;
  can_create_imports: boolean;
  limits: PlanLimits;
  usage: UsageSnapshot;
}

export interface BillingOverviewResponse {
  subscription: SubscriptionSummary;
  plans: PlanInfo[];
}

export interface BillingCheckoutRequest {
  plan_code: PlanCode;
}

export interface BillingCheckoutResponse {
  checkout_url: string;
  subscription: SubscriptionSummary;
}

export interface BillingEventItem {
  id: string;
  external_event_id: string;
  event_type: string;
  status: string;
  error_message?: string;
  processed_at?: string;
  reprocess_count: number;
  created_at: string;
}

export interface BillingEventListResponse {
  items: BillingEventItem[];
}

export interface CounterpartyCreateRequest {
  name: string;
  type: CounterpartyType;
  document?: string;
}

export interface CounterpartyItem {
  id: string;
  name: string;
  type: CounterpartyType;
  document?: string;
  created_at: string;
}

export interface CounterpartyListResponse {
  items: CounterpartyItem[];
}

export interface CostCenterCreateRequest {
  code: string;
  name: string;
}

export interface CostCenterItem {
  id: string;
  code: string;
  name: string;
  active: boolean;
  created_at: string;
}

export interface CostCenterListResponse {
  items: CostCenterItem[];
}

export interface TransactionLinkRequest {
  counterparty_id?: string;
  cost_center_id?: string;
}

export interface MonthlyReportItem {
  month: string;
  total_in: string;
  total_out: string;
  net: string;
  revenue: string;
}

export interface MonthlyReportResponse {
  items: MonthlyReportItem[];
}

export interface ProCounterpartyReportItem {
  counterparty_id: string;
  counterparty_name: string;
  entries: number;
  total: string;
}

export interface ProCounterpartyReportResponse {
  items: ProCounterpartyReportItem[];
}

export interface ProCostCenterReportItem {
  cost_center_id: string;
  code: string;
  name: string;
  entries: number;
  total: string;
}

export interface ProCostCenterReportResponse {
  items: ProCostCenterReportItem[];
}

export interface SupportTicketItem {
  id: string;
  tenant_id: string;
  user_id: string;
  assigned_admin_id?: string;
  status: TicketStatus;
  subject: string;
  latest_message?: string;
  created_at: string;
  updated_at: string;
}

export interface SupportTicketListResponse {
  items: SupportTicketItem[];
  page: number;
  page_size: number;
  total: number;
}

export interface SupportTicketCreateRequest {
  subject: string;
  message: string;
}

export interface SupportMessageItem {
  id: string;
  ticket_id: string;
  author_user_id: string;
  author_role: Role;
  message: string;
  internal_only: boolean;
  created_at: string;
}

export interface SupportMessageListResponse {
  items: SupportMessageItem[];
}

export interface SupportMessageCreateRequest {
  message: string;
  internal_only?: boolean;
}
