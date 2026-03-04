import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ProMeiPage from "./page";

const pushMock = vi.fn();
const meiMonthlyReportMock = vi.fn();
const listCounterpartiesMock = vi.fn();
const listCostCentersMock = vi.fn();
const proCounterpartyReportMock = vi.fn();
const proCostCenterReportMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

vi.mock("../../../components/session", () => ({
  getToken: () => "test-token",
}));

vi.mock("../../../components/api", () => ({
  api: {
    meiMonthlyReport: (...args: unknown[]) => meiMonthlyReportMock(...args),
    listCounterparties: (...args: unknown[]) => listCounterpartiesMock(...args),
    listCostCenters: (...args: unknown[]) => listCostCentersMock(...args),
    proCounterpartyReport: (...args: unknown[]) => proCounterpartyReportMock(...args),
    proCostCenterReport: (...args: unknown[]) => proCostCenterReportMock(...args),
    createCounterparty: vi.fn(),
    createCostCenter: vi.fn(),
    meiExportCsvUrl: vi.fn(() => "http://localhost/csv"),
    meiExportPdfUrl: vi.fn(() => "http://localhost/pdf"),
  },
}));

describe("ProMeiPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    meiMonthlyReportMock.mockResolvedValue({
      items: [{ month: "2026-03", total_in: "100.00", total_out: "50.00", net: "50.00", revenue: "100.00" }],
    });
    listCounterpartiesMock.mockResolvedValue({ items: [] });
    listCostCentersMock.mockResolvedValue({ items: [] });
    proCounterpartyReportMock.mockResolvedValue({ items: [] });
    proCostCenterReportMock.mockResolvedValue({ items: [] });
  });

  it("renderiza aba MEI com relatório mensal", async () => {
    render(<ProMeiPage />);

    expect(await screen.findByText("Recursos Pro/MEI")).toBeInTheDocument();
    expect(await screen.findByText(/Livro Caixa mensal/i)).toBeInTheDocument();
    expect(await screen.findByText("2026-03")).toBeInTheDocument();

    await waitFor(() => {
      expect(meiMonthlyReportMock).toHaveBeenCalledTimes(1);
    });
  });

  it("permite trocar para a aba de clientes/fornecedores", async () => {
    const user = userEvent.setup();
    render(<ProMeiPage />);

    const tabButton = await screen.findByRole("button", { name: /Clientes\/Fornecedores/i });
    await user.click(tabButton);

    expect(await screen.findByText(/Cadastro de clientes\/fornecedores/i)).toBeInTheDocument();
    expect(await screen.findByText(/Cadastro de centro de custo/i)).toBeInTheDocument();
  });
});
