import type {
  AdminOverviewResponse,
  AnalyticsResponse,
  ApplyRulesResponse,
  AuthResponse,
  BillingCheckoutRequest,
  BillingCheckoutResponse,
  BillingEventListResponse,
  BillingOverviewResponse,
  CostCenterCreateRequest,
  CostCenterItem,
  CostCenterListResponse,
  CategoryCreateRequest,
  CategoryItem,
  CategoryListResponse,
  CategoryUpdateRequest,
  ClassifyRawTransactionRequest,
  CounterpartyCreateRequest,
  CounterpartyItem,
  CounterpartyListResponse,
  CreateImportRequest,
  CurrentUserResponse,
  ChangePasswordRequest,
  LoginRequest,
  LedgerDailyResponse,
  ManualTransactionRequest,
  MessageResponse,
  MonthlyReportResponse,
  PresignRequest,
  PresignResponse,
  RuleCreateRequest,
  RuleImpactResponse,
  RuleItem,
  RuleListResponse,
  RuleTestRequest,
  RuleUpdateRequest,
  RawTransactionItem,
  RawTransactionListResponse,
  ReprocessResponse,
  RegisterRequest,
  SupportMessageCreateRequest,
  SupportMessageListResponse,
  SupportTicketCreateRequest,
  SupportTicketItem,
  SupportTicketListResponse,
  SaveClassifiedResponse,
  StatementImportListResponse,
  StatementImportSummary,
  TransactionListResponse,
  TransactionLinkRequest,
  UpdateProfileRequest,
  ProCounterpartyReportResponse,
  ProCostCenterReportResponse,
  PlanListResponse,
  UpdateRawTransactionRequest,
} from "./generated";

interface RequestOptions {
  token?: string;
}

function headers(token?: string): HeadersInit {
  const base: Record<string, string> = { "Content-Type": "application/json" };
  if (token) {
    base.Authorization = `Bearer ${token}`;
  }
  return base;
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const payload = await response.text();
    throw new Error(payload || `HTTP ${response.status}`);
  }
  return (await response.json()) as T;
}

export function createApiClient(baseUrl: string) {
  return {
    async health(): Promise<{ status: string }> {
      const response = await fetch(`${baseUrl}/health`);
      return parseResponse(response);
    },
    async register(payload: RegisterRequest): Promise<AuthResponse> {
      const response = await fetch(`${baseUrl}/auth/register`, {
        method: "POST",
        headers: headers(),
        body: JSON.stringify(payload),
      });
      return parseResponse<AuthResponse>(response);
    },
    async login(payload: LoginRequest): Promise<AuthResponse> {
      const response = await fetch(`${baseUrl}/auth/login`, {
        method: "POST",
        headers: headers(),
        body: JSON.stringify(payload),
      });
      return parseResponse<AuthResponse>(response);
    },
    async logout(options: RequestOptions): Promise<MessageResponse> {
      const response = await fetch(`${baseUrl}/auth/logout`, {
        method: "POST",
        headers: headers(options.token),
      });
      return parseResponse<MessageResponse>(response);
    },
    async me(options: RequestOptions): Promise<CurrentUserResponse> {
      const response = await fetch(`${baseUrl}/auth/me`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<CurrentUserResponse>(response);
    },
    async updateProfile(payload: UpdateProfileRequest, options: RequestOptions): Promise<CurrentUserResponse> {
      const response = await fetch(`${baseUrl}/auth/me`, {
        method: "PATCH",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<CurrentUserResponse>(response);
    },
    async changePassword(payload: ChangePasswordRequest, options: RequestOptions): Promise<MessageResponse> {
      const response = await fetch(`${baseUrl}/auth/change-password`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<MessageResponse>(response);
    },
    async adminOverview(options: RequestOptions): Promise<AdminOverviewResponse> {
      const response = await fetch(`${baseUrl}/admin/overview`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<AdminOverviewResponse>(response);
    },
    async presignImport(payload: PresignRequest, options: RequestOptions): Promise<PresignResponse> {
      const response = await fetch(`${baseUrl}/imports/presign`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<PresignResponse>(response);
    },
    async createImport(payload: CreateImportRequest, options: RequestOptions): Promise<StatementImportSummary> {
      const response = await fetch(`${baseUrl}/imports`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<StatementImportSummary>(response);
    },
    async listImports(options: RequestOptions): Promise<StatementImportListResponse> {
      const response = await fetch(`${baseUrl}/imports`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<StatementImportListResponse>(response);
    },
    async getImport(importId: string, options: RequestOptions): Promise<StatementImportSummary> {
      const response = await fetch(`${baseUrl}/imports/${importId}`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<StatementImportSummary>(response);
    },
    async deleteImport(importId: string, options: RequestOptions & { force?: boolean }): Promise<MessageResponse> {
      const query = new URLSearchParams();
      if (options.force) query.set("force", "true");
      const response = await fetch(`${baseUrl}/imports/${importId}?${query.toString()}`, {
        method: "DELETE",
        headers: headers(options.token),
      });
      return parseResponse<MessageResponse>(response);
    },
    async listRawTransactions(
      params: { status_filter?: "all" | "pending" | "classified"; bank_or_account?: string; q?: string },
      options: RequestOptions,
    ): Promise<RawTransactionListResponse> {
      const query = new URLSearchParams();
      if (params.status_filter) query.set("status_filter", params.status_filter);
      if (params.bank_or_account) query.set("bank_or_account", params.bank_or_account);
      if (params.q) query.set("q", params.q);

      const response = await fetch(`${baseUrl}/inbox/raw-transactions?${query.toString()}`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<RawTransactionListResponse>(response);
    },
    async updateRawTransaction(id: string, payload: UpdateRawTransactionRequest, options: RequestOptions): Promise<RawTransactionItem> {
      const response = await fetch(`${baseUrl}/inbox/raw-transactions/${id}`, {
        method: "PATCH",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<RawTransactionItem>(response);
    },
    async deleteRawTransaction(id: string, options: RequestOptions): Promise<MessageResponse> {
      const response = await fetch(`${baseUrl}/inbox/raw-transactions/${id}`, {
        method: "DELETE",
        headers: headers(options.token),
      });
      return parseResponse<MessageResponse>(response);
    },
    async classifyRawTransaction(id: string, payload: ClassifyRawTransactionRequest, options: RequestOptions): Promise<RawTransactionItem> {
      const response = await fetch(`${baseUrl}/inbox/raw-transactions/${id}/classify`, {
        method: "PATCH",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<RawTransactionItem>(response);
    },
    async saveClassified(options: RequestOptions): Promise<SaveClassifiedResponse> {
      const response = await fetch(`${baseUrl}/inbox/save-classified`, {
        method: "POST",
        headers: headers(options.token),
      });
      return parseResponse<SaveClassifiedResponse>(response);
    },
    async createManualRawTransaction(payload: ManualTransactionRequest, options: RequestOptions): Promise<RawTransactionItem> {
      const response = await fetch(`${baseUrl}/inbox/manual`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<RawTransactionItem>(response);
    },
    async listTransactions(options: RequestOptions): Promise<TransactionListResponse> {
      const response = await fetch(`${baseUrl}/inbox/transactions`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<TransactionListResponse>(response);
    },
    async listLedgerDaily(
      params: {
        start_date?: string;
        end_date?: string;
        year?: number;
        month?: number;
        bank_or_account?: string;
        category_id?: string;
      },
      options: RequestOptions,
    ): Promise<LedgerDailyResponse> {
      const query = new URLSearchParams();
      if (params.start_date) query.set("start_date", params.start_date);
      if (params.end_date) query.set("end_date", params.end_date);
      if (params.year) query.set("year", String(params.year));
      if (params.month) query.set("month", String(params.month));
      if (params.bank_or_account) query.set("bank_or_account", params.bank_or_account);
      if (params.category_id) query.set("category_id", params.category_id);

      const response = await fetch(`${baseUrl}/inbox/ledger/daily?${query.toString()}`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<LedgerDailyResponse>(response);
    },
    async listAnalytics(
      params: {
        start_date?: string;
        end_date?: string;
        year?: number;
        month?: number;
        bank_or_account?: string;
        category_id?: string;
        top_limit?: number;
      },
      options: RequestOptions,
    ): Promise<AnalyticsResponse> {
      const query = new URLSearchParams();
      if (params.start_date) query.set("start_date", params.start_date);
      if (params.end_date) query.set("end_date", params.end_date);
      if (params.year) query.set("year", String(params.year));
      if (params.month) query.set("month", String(params.month));
      if (params.bank_or_account) query.set("bank_or_account", params.bank_or_account);
      if (params.category_id) query.set("category_id", params.category_id);
      if (params.top_limit) query.set("top_limit", String(params.top_limit));

      const response = await fetch(`${baseUrl}/inbox/analytics?${query.toString()}`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<AnalyticsResponse>(response);
    },
    async billingOverview(options: RequestOptions): Promise<BillingOverviewResponse> {
      const response = await fetch(`${baseUrl}/billing/subscription`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<BillingOverviewResponse>(response);
    },
    async billingPlans(options: RequestOptions): Promise<PlanListResponse> {
      const response = await fetch(`${baseUrl}/billing/plans`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<PlanListResponse>(response);
    },
    async billingCheckout(payload: BillingCheckoutRequest, options: RequestOptions): Promise<BillingCheckoutResponse> {
      const response = await fetch(`${baseUrl}/billing/checkout`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<BillingCheckoutResponse>(response);
    },
    async billingEvents(options: RequestOptions): Promise<BillingEventListResponse> {
      const response = await fetch(`${baseUrl}/billing/events`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<BillingEventListResponse>(response);
    },
    async listCounterparties(options: RequestOptions): Promise<CounterpartyListResponse> {
      const response = await fetch(`${baseUrl}/pro/counterparties`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<CounterpartyListResponse>(response);
    },
    async createCounterparty(payload: CounterpartyCreateRequest, options: RequestOptions): Promise<CounterpartyItem> {
      const response = await fetch(`${baseUrl}/pro/counterparties`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<CounterpartyItem>(response);
    },
    async listCostCenters(options: RequestOptions): Promise<CostCenterListResponse> {
      const response = await fetch(`${baseUrl}/pro/cost-centers`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<CostCenterListResponse>(response);
    },
    async createCostCenter(payload: CostCenterCreateRequest, options: RequestOptions): Promise<CostCenterItem> {
      const response = await fetch(`${baseUrl}/pro/cost-centers`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<CostCenterItem>(response);
    },
    async linkTransactionEntities(id: string, payload: TransactionLinkRequest, options: RequestOptions): Promise<MessageResponse> {
      const response = await fetch(`${baseUrl}/pro/transactions/${id}`, {
        method: "PATCH",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<MessageResponse>(response);
    },
    async proCounterpartyReport(options: RequestOptions): Promise<ProCounterpartyReportResponse> {
      const response = await fetch(`${baseUrl}/pro/reports/counterparties`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<ProCounterpartyReportResponse>(response);
    },
    async proCostCenterReport(options: RequestOptions): Promise<ProCostCenterReportResponse> {
      const response = await fetch(`${baseUrl}/pro/reports/cost-centers`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<ProCostCenterReportResponse>(response);
    },
    async listSupportTickets(options: RequestOptions): Promise<SupportTicketListResponse> {
      const response = await fetch(`${baseUrl}/support/tickets`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<SupportTicketListResponse>(response);
    },
    async createSupportTicket(payload: SupportTicketCreateRequest, options: RequestOptions): Promise<SupportTicketItem> {
      const response = await fetch(`${baseUrl}/support/tickets`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<SupportTicketItem>(response);
    },
    async listSupportMessages(ticketId: string, options: RequestOptions): Promise<SupportMessageListResponse> {
      const response = await fetch(`${baseUrl}/support/tickets/${ticketId}/messages`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<SupportMessageListResponse>(response);
    },
    async createSupportMessage(ticketId: string, payload: SupportMessageCreateRequest, options: RequestOptions): Promise<MessageResponse> {
      const response = await fetch(`${baseUrl}/support/tickets/${ticketId}/messages`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<MessageResponse>(response);
    },
    async meiMonthlyReport(params: { year: number }, options: RequestOptions): Promise<MonthlyReportResponse> {
      const query = new URLSearchParams({ year: String(params.year) });
      const response = await fetch(`${baseUrl}/mei/reports/monthly?${query.toString()}`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<MonthlyReportResponse>(response);
    },
    meiExportCsvUrl(params: { year: number }): string {
      const query = new URLSearchParams({ year: String(params.year) });
      return `${baseUrl}/mei/reports/export.csv?${query.toString()}`;
    },
    meiExportPdfUrl(params: { year: number }): string {
      const query = new URLSearchParams({ year: String(params.year) });
      return `${baseUrl}/mei/reports/export.pdf?${query.toString()}`;
    },
    async listCategories(options: RequestOptions): Promise<CategoryListResponse> {
      const response = await fetch(`${baseUrl}/categories`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<CategoryListResponse>(response);
    },
    async createCategory(payload: CategoryCreateRequest, options: RequestOptions): Promise<CategoryItem> {
      const response = await fetch(`${baseUrl}/categories`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<CategoryItem>(response);
    },
    async updateCategory(id: string, payload: CategoryUpdateRequest, options: RequestOptions): Promise<CategoryItem> {
      const response = await fetch(`${baseUrl}/categories/${id}`, {
        method: "PATCH",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<CategoryItem>(response);
    },
    async deleteCategory(id: string, options: RequestOptions): Promise<MessageResponse> {
      const response = await fetch(`${baseUrl}/categories/${id}`, {
        method: "DELETE",
        headers: headers(options.token),
      });
      return parseResponse<MessageResponse>(response);
    },
    async listRules(options: RequestOptions): Promise<RuleListResponse> {
      const response = await fetch(`${baseUrl}/rules`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<RuleListResponse>(response);
    },
    async createRule(payload: RuleCreateRequest, options: RequestOptions): Promise<RuleItem> {
      const response = await fetch(`${baseUrl}/rules`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<RuleItem>(response);
    },
    async updateRule(id: string, payload: RuleUpdateRequest, options: RequestOptions): Promise<RuleItem> {
      const response = await fetch(`${baseUrl}/rules/${id}`, {
        method: "PATCH",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<RuleItem>(response);
    },
    async deleteRule(id: string, options: RequestOptions): Promise<MessageResponse> {
      const response = await fetch(`${baseUrl}/rules/${id}`, {
        method: "DELETE",
        headers: headers(options.token),
      });
      return parseResponse<MessageResponse>(response);
    },
    async testRule(payload: RuleTestRequest, options: RequestOptions): Promise<RuleImpactResponse> {
      const response = await fetch(`${baseUrl}/rules/test`, {
        method: "POST",
        headers: headers(options.token),
        body: JSON.stringify(payload),
      });
      return parseResponse<RuleImpactResponse>(response);
    },
    async testSavedRule(id: string, options: RequestOptions): Promise<RuleImpactResponse> {
      const response = await fetch(`${baseUrl}/rules/${id}/test`, {
        method: "POST",
        headers: headers(options.token),
      });
      return parseResponse<RuleImpactResponse>(response);
    },
    async applyPendingRules(options: RequestOptions): Promise<ApplyRulesResponse> {
      const response = await fetch(`${baseUrl}/rules/apply-pending`, {
        method: "POST",
        headers: headers(options.token),
      });
      return parseResponse<ApplyRulesResponse>(response);
    },
    async adminListImports(options: RequestOptions): Promise<StatementImportListResponse> {
      const response = await fetch(`${baseUrl}/admin/imports`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<StatementImportListResponse>(response);
    },
    async adminGetImport(importId: string, options: RequestOptions): Promise<StatementImportSummary> {
      const response = await fetch(`${baseUrl}/admin/imports/${importId}`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<StatementImportSummary>(response);
    },
    async adminReprocessImport(importId: string, options: RequestOptions): Promise<ReprocessResponse> {
      const response = await fetch(`${baseUrl}/admin/imports/${importId}/reprocess`, {
        method: "POST",
        headers: headers(options.token),
      });
      return parseResponse<ReprocessResponse>(response);
    },
    async adminBillingSubscriptions(options: RequestOptions): Promise<BillingEventListResponse> {
      const response = await fetch(`${baseUrl}/admin/billing/subscriptions`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<BillingEventListResponse>(response);
    },
    async adminBillingWebhooks(options: RequestOptions): Promise<BillingEventListResponse> {
      const response = await fetch(`${baseUrl}/admin/billing/webhooks`, {
        method: "GET",
        headers: headers(options.token),
      });
      return parseResponse<BillingEventListResponse>(response);
    },
    async adminBillingReprocessWebhook(eventId: string, options: RequestOptions): Promise<MessageResponse> {
      const response = await fetch(`${baseUrl}/admin/billing/webhooks/${eventId}/reprocess`, {
        method: "POST",
        headers: headers(options.token),
      });
      return parseResponse<MessageResponse>(response);
    },
  };
}
