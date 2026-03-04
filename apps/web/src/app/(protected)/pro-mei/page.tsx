"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, EmptyState, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";
import type {
  BillingOverviewResponse,
  CostCenterItem,
  CounterpartyItem,
  MonthlyReportItem,
  ProCostCenterReportItem,
  ProCounterpartyReportItem,
} from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

type ActiveTab = "mei" | "pro";

export default function ProMeiPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<ActiveTab>("mei");
  const [year, setYear] = useState(String(new Date().getUTCFullYear()));
  const [monthly, setMonthly] = useState<MonthlyReportItem[]>([]);
  const [counterparties, setCounterparties] = useState<CounterpartyItem[]>([]);
  const [costCenters, setCostCenters] = useState<CostCenterItem[]>([]);
  const [counterpartyReport, setCounterpartyReport] = useState<ProCounterpartyReportItem[]>([]);
  const [costCenterReport, setCostCenterReport] = useState<ProCostCenterReportItem[]>([]);
  const [counterpartyName, setCounterpartyName] = useState("");
  const [counterpartyType, setCounterpartyType] = useState<"client" | "supplier" | "both">("both");
  const [costCenterCode, setCostCenterCode] = useState("");
  const [costCenterName, setCostCenterName] = useState("");
  const [billing, setBilling] = useState<BillingOverviewResponse | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function loadData() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const selectedYear = Number(year) || new Date().getUTCFullYear();
    const [monthlyResponse, counterpartiesResponse, costCentersResponse, counterpartyReportResponse, costCenterReportResponse, billingResponse] = await Promise.all([
      api.meiMonthlyReport({ year: selectedYear }, { token }),
      api.listCounterparties({ token }),
      api.listCostCenters({ token }),
      api.proCounterpartyReport({ token }),
      api.proCostCenterReport({ token }),
      api.billingOverview({ token }),
    ]);

    setMonthly(monthlyResponse.items);
    setCounterparties(counterpartiesResponse.items);
    setCostCenters(costCentersResponse.items);
    setCounterpartyReport(counterpartyReportResponse.items);
    setCostCenterReport(costCenterReportResponse.items);
    setBilling(billingResponse);
  }

  useEffect(() => {
    void loadData()
      .catch((error) => setToasts([{ id: toastId, message: `Falha ao carregar recursos Pro/MEI: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, [toastId]);

  async function reload() {
    setLoading(true);
    try {
      await loadData();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao atualizar dados: ${String(error)}` }]);
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateCounterparty() {
    const token = getToken();
    if (!token || counterpartyName.trim().length < 2) return;
    try {
      await api.createCounterparty({ name: counterpartyName.trim(), type: counterpartyType }, { token });
      setCounterpartyName("");
      await reload();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao criar cliente/fornecedor: ${String(error)}` }]);
    }
  }

  async function handleCreateCostCenter() {
    const token = getToken();
    if (!token || costCenterCode.trim().length < 2 || costCenterName.trim().length < 2) return;
    try {
      await api.createCostCenter({ code: costCenterCode.trim(), name: costCenterName.trim() }, { token });
      setCostCenterCode("");
      setCostCenterName("");
      await reload();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao criar centro de custo: ${String(error)}` }]);
    }
  }

  return (
    <>
      <PageHeader
        title="Pro/MEI"
        subtitle="Recursos avançados de negócio, relatórios e centros de custo"
      />

      {billing && !billing.subscription.limits.pro_mei ? (
        <Card title="Recurso bloqueado no plano atual">
          <p>Seu plano não inclui os recursos Pro/MEI. Faça upgrade para liberar relatórios avançados e gestão por centro de custo.</p>
          <Button onClick={() => router.push("/payments")}>Fazer upgrade</Button>
        </Card>
      ) : null}

      <div className="row" style={{ marginBottom: "0.8rem" }}>
        <Button variant={tab === "mei" ? "warning" : "ghost"} onClick={() => setTab("mei")}>MEI • Livro Caixa</Button>
        <Button variant={tab === "pro" ? "warning" : "ghost"} onClick={() => setTab("pro")}>Clientes/Fornecedores • Centro de Custo</Button>
      </div>

      {loading ? (
        <div style={{ display: "grid", gap: "0.8rem" }}>
          <Skeleton height={120} />
          <Skeleton height={120} />
        </div>
      ) : billing && !billing.subscription.limits.pro_mei ? (
        <Card title="Pro/MEI indisponível">
          <p>Faça upgrade do plano para usar os recursos avançados Pro/MEI.</p>
          <Button onClick={() => router.push("/payments")}>Ir para planos</Button>
        </Card>
      ) : tab === "mei" ? (
        <>
          <Card title="Livro Caixa mensal (MEI)">
            <div className="row" style={{ marginBottom: 8 }}>
              <input className="fin-input" placeholder="Ano" value={year} onChange={(event) => setYear(event.target.value)} />
              <Button onClick={() => void reload()}>Atualizar</Button>
              <Button
                variant="ghost"
                onClick={() => {
                  const url = api.meiExportCsvUrl({ year: Number(year) || new Date().getUTCFullYear() });
                  window.open(url, "_blank");
                }}
              >
                Exportar CSV
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  const url = api.meiExportPdfUrl({ year: Number(year) || new Date().getUTCFullYear() });
                  window.open(url, "_blank");
                }}
              >
                Exportar PDF
              </Button>
            </div>
            {monthly.length === 0 ? (
              <EmptyState title="Sem dados no período" description="Não há lançamentos para montar o livro caixa desse ano." />
            ) : (
              <div style={{ display: "grid", gap: "0.6rem" }}>
                {monthly.map((item) => (
                  <Card key={item.month} title={item.month}>
                    <p>Entradas: {item.total_in}</p>
                    <p>Saídas: {item.total_out}</p>
                    <p>Líquido: {item.net}</p>
                    <p>Faturamento: {item.revenue}</p>
                  </Card>
                ))}
              </div>
            )}
          </Card>
        </>
      ) : (
        <>
          <Card title="Cadastro de clientes/fornecedores">
            <div className="row" style={{ marginBottom: 8 }}>
              <input
                className="fin-input"
                placeholder="Nome"
                value={counterpartyName}
                onChange={(event) => setCounterpartyName(event.target.value)}
              />
              <select
                className="fin-select"
                value={counterpartyType}
                onChange={(event) => setCounterpartyType(event.target.value as "client" | "supplier" | "both")}
              >
                <option value="both">Ambos</option>
                <option value="client">Cliente</option>
                <option value="supplier">Fornecedor</option>
              </select>
              <Button onClick={() => void handleCreateCounterparty()}>Salvar</Button>
            </div>
            {counterparties.length === 0 ? (
              <EmptyState title="Sem cadastro" description="Cadastre clientes e fornecedores para vincular aos lançamentos." />
            ) : (
              <div style={{ display: "grid", gap: "0.6rem" }}>
                {counterparties.map((item) => (
                  <Card key={item.id} title={item.name}>
                    <small>Tipo: {item.type}</small>
                  </Card>
                ))}
              </div>
            )}
          </Card>

          <Card title="Cadastro de centro de custo">
            <div className="row" style={{ marginBottom: 8 }}>
              <input className="fin-input" placeholder="Código" value={costCenterCode} onChange={(event) => setCostCenterCode(event.target.value)} />
              <input className="fin-input" placeholder="Nome" value={costCenterName} onChange={(event) => setCostCenterName(event.target.value)} />
              <Button onClick={() => void handleCreateCostCenter()}>Salvar</Button>
            </div>
            {costCenters.length === 0 ? (
              <EmptyState title="Sem centros de custo" description="Cadastre os centros para começar a acompanhar relatórios." />
            ) : (
              <div style={{ display: "grid", gap: "0.6rem" }}>
                {costCenters.map((item) => (
                  <Card key={item.id} title={`${item.code} • ${item.name}`}>
                    <small>{item.active ? "Ativo" : "Inativo"}</small>
                  </Card>
                ))}
              </div>
            )}
          </Card>

          <Card title="Relatório por cliente/fornecedor">
            {counterpartyReport.length === 0 ? (
              <EmptyState title="Sem relatório" description="Sem lançamentos vinculados a clientes/fornecedores." />
            ) : (
              <div style={{ display: "grid", gap: "0.6rem" }}>
                {counterpartyReport.map((item) => (
                  <Card key={item.counterparty_id} title={item.counterparty_name}>
                    <p>Lançamentos: {item.entries}</p>
                    <p>Total: {item.total}</p>
                  </Card>
                ))}
              </div>
            )}
          </Card>

          <Card title="Relatório por centro de custo">
            {costCenterReport.length === 0 ? (
              <EmptyState title="Sem relatório" description="Sem lançamentos vinculados a centros de custo." />
            ) : (
              <div style={{ display: "grid", gap: "0.6rem" }}>
                {costCenterReport.map((item) => (
                  <Card key={item.cost_center_id} title={`${item.code} • ${item.name}`}>
                    <p>Lançamentos: {item.entries}</p>
                    <p>Total: {item.total}</p>
                  </Card>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
      <ToastHost items={toasts} />
    </>
  );
}
