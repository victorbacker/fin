import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminBillingPage from "./page";

const pushMock = vi.fn();
const adminBillingSubscriptionsMock = vi.fn();
const adminBillingWebhooksMock = vi.fn();
const adminBillingReprocessWebhookMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

vi.mock("../../../components/session", () => ({
  getToken: () => "admin-token",
}));

vi.mock("../../../components/api", () => ({
  api: {
    adminBillingSubscriptions: (...args: unknown[]) => adminBillingSubscriptionsMock(...args),
    adminBillingWebhooks: (...args: unknown[]) => adminBillingWebhooksMock(...args),
    adminBillingReprocessWebhook: (...args: unknown[]) => adminBillingReprocessWebhookMock(...args),
  },
}));

describe("AdminBillingPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    adminBillingSubscriptionsMock.mockResolvedValue({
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
    adminBillingWebhooksMock.mockResolvedValue({
      items: [
        {
          id: "evt-2",
          event_type: "subscription_authorized_payment",
          status: "failed",
          external_event_id: "mp-evt-2",
          reprocess_count: 1,
          created_at: new Date().toISOString(),
          error_message: "timeout",
        },
      ],
    });
    adminBillingReprocessWebhookMock.mockResolvedValue({ message: "Webhook reprocessado com idempotência" });
  });

  it("renderiza timeline e webhooks", async () => {
    render(<AdminBillingPage />);

    expect(await screen.findByText("Admin • Billing")).toBeInTheDocument();
    expect(await screen.findByText(/Assinaturas • Timeline/i)).toBeInTheDocument();
    expect(await screen.findByText(/Webhooks \(falhas e reprocessamento\)/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(adminBillingSubscriptionsMock).toHaveBeenCalledTimes(1);
      expect(adminBillingWebhooksMock).toHaveBeenCalledTimes(1);
    });
  });

  it("reprocessa webhook ao clicar no botão", async () => {
    const user = userEvent.setup();
    render(<AdminBillingPage />);

    const button = await screen.findByRole("button", { name: "Reprocessar" });
    await user.click(button);

    await waitFor(() => {
      expect(adminBillingReprocessWebhookMock).toHaveBeenCalledWith("evt-2", { token: "admin-token" });
    });
  });
});
