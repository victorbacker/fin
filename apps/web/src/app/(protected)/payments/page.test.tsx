import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import PaymentsPage from "./page";

const pushMock = vi.fn();
const billingOverviewMock = vi.fn();
const billingEventsMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

vi.mock("../../../components/session", () => ({
  getToken: () => "test-token",
}));

vi.mock("../../../components/api", () => ({
  api: {
    billingOverview: (...args: unknown[]) => billingOverviewMock(...args),
    billingEvents: (...args: unknown[]) => billingEventsMock(...args),
    billingCheckout: vi.fn(),
  },
}));

describe("PaymentsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    billingOverviewMock.mockResolvedValue({
      subscription: {
        plan_code: "basic",
        status: "active",
        can_create_imports: true,
        limits: { imports_per_month: 3, max_accounts: 2, max_rules: 10, pro_mei: false },
        usage: { imports_this_month: 1, rules_count: 2, accounts_count: 1 },
      },
      plans: [
        {
          code: "basic",
          name: "Básico",
          price_monthly: "14.99",
          limits: { imports_per_month: 3, max_accounts: 2, max_rules: 10, pro_mei: false },
        },
      ],
    });
    billingEventsMock.mockResolvedValue({
      items: [
        {
          id: "evt-1",
          event_type: "subscription_preapproval",
          status: "processed",
          external_event_id: "mp-evt-1",
          reprocess_count: 0,
          created_at: new Date().toISOString(),
        },
      ],
    });
  });

  it("renderiza dados de assinatura e histórico", async () => {
    render(<PaymentsPage />);

    expect(await screen.findByText("Pagamentos e Plano")).toBeInTheDocument();
    expect(await screen.findByText(/Plano: basic/i)).toBeInTheDocument();
    expect(await screen.findByText(/Status: active/i)).toBeInTheDocument();
    expect(await screen.findByText(/subscription_preapproval/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(billingOverviewMock).toHaveBeenCalledTimes(1);
      expect(billingEventsMock).toHaveBeenCalledTimes(1);
    });
  });

  it("navega para dashboard pelo botão", async () => {
    const user = userEvent.setup();
    render(<PaymentsPage />);

    const button = await screen.findByRole("button", { name: "Dashboard" });
    await user.click(button);

    expect(pushMock).toHaveBeenCalledWith("/dashboard");
  });
});
