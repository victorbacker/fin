"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, FilterBar, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";
import type { AnalyticsResponse, CategoryItem } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

const moneyFormatter = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const monthOptions = [
  { value: "1", label: "Janeiro" },
  { value: "2", label: "Fevereiro" },
  { value: "3", label: "Março" },
  { value: "4", label: "Abril" },
  { value: "5", label: "Maio" },
  { value: "6", label: "Junho" },
  { value: "7", label: "Julho" },
  { value: "8", label: "Agosto" },
  { value: "9", label: "Setembro" },
  { value: "10", label: "Outubro" },
  { value: "11", label: "Novembro" },
  { value: "12", label: "Dezembro" },
];

const palette = ["var(--primary)", "var(--success)", "var(--warning)", "var(--danger)", "var(--muted)"];

type Segment = {
  label: string;
  value: number;
  color: string;
  percentage: number;
};

function toNumber(value: string): number {
  return Number(value || "0");
}

function buildDonutSegments(data: AnalyticsResponse): Segment[] {
  const total = data.category_breakdown.reduce((acc, item) => acc + toNumber(item.absolute_total), 0);
  if (total <= 0) return [];

  return data.category_breakdown.slice(0, 8).map((item, index) => {
    const value = toNumber(item.absolute_total);
    return {
      label: item.category_name,
      value,
      color: palette[index % palette.length] ?? "var(--muted)",
      percentage: (value / total) * 100,
    };
  });
}

function donutBackground(segments: Segment[]): string {
  if (segments.length === 0) {
    return "var(--surface-soft)";
  }

  let acc = 0;
  const parts = segments.map((segment) => {
    const start = acc;
    const end = acc + segment.percentage;
    acc = end;
    return `${segment.color} ${start}% ${end}%`;
  });
  return `conic-gradient(${parts.join(", ")})`;
}

function buildBalancePoints(data: AnalyticsResponse): Array<{ x: number; y: number; label: string; value: number }> {
  if (data.balance_evolution.length === 0) return [];

  const width = 480;
  const height = 180;
  const pad = 18;
  const values = data.balance_evolution.map((point) => toNumber(point.balance));
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(max - min, 1);

  return data.balance_evolution.map((point, index, all) => {
    const x = all.length === 1 ? width / 2 : pad + (index * (width - pad * 2)) / (all.length - 1);
    const y = height - pad - ((toNumber(point.balance) - min) / span) * (height - pad * 2);
    return {
      x,
      y,
      label: new Date(point.date).toLocaleDateString("pt-BR", { timeZone: "UTC" }),
      value: toNumber(point.balance),
    };
  });
}

export default function GraphsPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [year, setYear] = useState(String(new Date().getUTCFullYear()));
  const [month, setMonth] = useState(String(new Date().getUTCMonth() + 1));
  const [bankOrAccount, setBankOrAccount] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function loadCategories() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }
    const response = await api.listCategories({ token });
    setCategories(response.items);
  }

  async function loadAnalytics() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const response = await api.listAnalytics(
      {
        year: year ? Number(year) : undefined,
        month: month ? Number(month) : undefined,
        bank_or_account: bankOrAccount || undefined,
        category_id: categoryId || undefined,
        top_limit: 10,
      },
      { token },
    );
    setAnalytics(response);
  }

  useEffect(() => {
    void Promise.all([loadCategories(), loadAnalytics()])
      .catch((error) => {
        setToasts([{ id: toastId, message: `Falha ao carregar gráficos: ${String(error)}` }]);
      })
      .finally(() => setLoading(false));
  }, [router]);

  async function applyFilters() {
    try {
      setLoading(true);
      await loadAnalytics();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao aplicar filtros: ${String(error)}` }]);
    } finally {
      setLoading(false);
    }
  }

  function clearFilters() {
    setYear(String(new Date().getUTCFullYear()));
    setMonth(String(new Date().getUTCMonth() + 1));
    setBankOrAccount("");
    setCategoryId("");
  }

  const donutSegments = analytics ? buildDonutSegments(analytics) : [];
  const balancePoints = analytics ? buildBalancePoints(analytics) : [];
  const path = balancePoints.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`).join(" ");
  const hasData =
    analytics !== null &&
    (analytics.balance_evolution.length > 0 ||
      analytics.category_breakdown.length > 0 ||
      analytics.top_expenses.length > 0 ||
      analytics.top_incomes.length > 0 ||
      toNumber(analytics.monthly.total_in) > 0 ||
      toNumber(analytics.monthly.total_out) > 0 ||
      toNumber(analytics.yearly.total_in) > 0 ||
      toNumber(analytics.yearly.total_out) > 0);

  return (
    <>
      <PageHeader
        title="Gráficos"
        subtitle="Evolução do saldo, distribuição por categoria e ranking de gastos/recebimentos"
      />

      <FilterBar>
        <input className="fin-input" placeholder="Ano" value={year} onChange={(event) => setYear(event.target.value)} />
        <select className="fin-select" value={month} onChange={(event) => setMonth(event.target.value)}>
          {monthOptions.map((item) => (
            <option key={item.value} value={item.value}>{item.label}</option>
          ))}
        </select>
        <input
          className="fin-input"
          placeholder="Conta/Banco"
          value={bankOrAccount}
          onChange={(event) => setBankOrAccount(event.target.value)}
        />
        <select className="fin-select" value={categoryId} onChange={(event) => setCategoryId(event.target.value)}>
          <option value="">Categoria</option>
          {categories.map((category) => (
            <option key={category.id} value={category.id}>{category.name}</option>
          ))}
        </select>
        <Button onClick={() => void applyFilters()}>Aplicar filtros</Button>
        <Button variant="ghost" onClick={clearFilters}>Limpar</Button>
      </FilterBar>

      {loading ? (
        <div style={{ display: "grid", gap: "0.8rem", marginTop: "0.8rem" }}>
          <Skeleton height={120} />
          <Skeleton height={220} />
          <Skeleton height={220} />
        </div>
      ) : !analytics || !hasData ? (
        <Card title="Gráficos premium">
          <EmptyState title="Sem dados para exibir" description="Salve transações no período para visualizar os gráficos reais." />
        </Card>
      ) : (
        <div style={{ display: "grid", gap: "0.8rem", marginTop: "0.8rem" }}>
          <Card title="Entradas vs Saídas (mensal e anual)">
            <div style={{ display: "grid", gap: "0.8rem", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))" }}>
              <Card title={`Mensal (${analytics.monthly.period_label})`}>
                <div className="row" style={{ justifyContent: "space-between" }} title="Entradas do mês selecionado">
                  <Chip tone="entry">Entradas</Chip>
                  <strong>{moneyFormatter.format(toNumber(analytics.monthly.total_in))}</strong>
                </div>
                <div className="row" style={{ justifyContent: "space-between", marginTop: "0.5rem" }} title="Saídas do mês selecionado">
                  <Chip tone="exit">Saídas</Chip>
                  <strong>{moneyFormatter.format(toNumber(analytics.monthly.total_out))}</strong>
                </div>
              </Card>
              <Card title={`Anual (${analytics.yearly.period_label})`}>
                <div className="row" style={{ justifyContent: "space-between" }} title="Entradas do ano selecionado">
                  <Chip tone="entry">Entradas</Chip>
                  <strong>{moneyFormatter.format(toNumber(analytics.yearly.total_in))}</strong>
                </div>
                <div className="row" style={{ justifyContent: "space-between", marginTop: "0.5rem" }} title="Saídas do ano selecionado">
                  <Chip tone="exit">Saídas</Chip>
                  <strong>{moneyFormatter.format(toNumber(analytics.yearly.total_out))}</strong>
                </div>
              </Card>
            </div>
          </Card>

          <Card title="Evolução do saldo (linha)">
            {balancePoints.length === 0 ? (
              <EmptyState title="Sem evolução no período" description="Ajuste os filtros para gerar a linha de saldo." />
            ) : (
              <div>
                <svg viewBox="0 0 480 180" width="100%" height="180" role="img" aria-label="Evolução do saldo">
                  <line x1="18" y1="162" x2="462" y2="162" stroke="var(--border)" strokeWidth="1" />
                  <path d={path} fill="none" stroke="var(--primary)" strokeWidth="2.5" />
                  {balancePoints.map((point, index) => (
                    <circle key={`${point.label}-${index}`} cx={point.x} cy={point.y} r="3.5" fill="var(--primary)">
                      <title>{`${point.label}: ${moneyFormatter.format(point.value)}`}</title>
                    </circle>
                  ))}
                </svg>
                <small style={{ color: "var(--muted)" }}>Legenda: cada ponto representa o saldo acumulado diário.</small>
              </div>
            )}
          </Card>

          <Card title="Por categoria (donut/pizza + lista)">
            {donutSegments.length === 0 ? (
              <EmptyState title="Sem categorias no período" description="Não há lançamentos categorizados para montar o donut." />
            ) : (
              <div style={{ display: "grid", gap: "0.8rem", gridTemplateColumns: "minmax(180px, 240px) 1fr", alignItems: "center" }}>
                <div
                  aria-label="Distribuição por categoria"
                  title="Distribuição percentual por categoria"
                  style={{
                    width: "180px",
                    height: "180px",
                    borderRadius: "50%",
                    background: donutBackground(donutSegments),
                    border: "1px solid var(--border)",
                    position: "relative",
                    margin: "0 auto",
                  }}
                >
                  <div
                    style={{
                      position: "absolute",
                      inset: "50% auto auto 50%",
                      width: "78px",
                      height: "78px",
                      borderRadius: "50%",
                      transform: "translate(-50%, -50%)",
                      background: "var(--surface)",
                      border: "1px solid var(--border)",
                    }}
                  />
                </div>
                <div style={{ display: "grid", gap: "0.4rem" }}>
                  {donutSegments.map((segment) => (
                    <div key={segment.label} className="row" style={{ justifyContent: "space-between" }} title={`${segment.label}: ${segment.percentage.toFixed(1)}%`}>
                      <div className="row">
                        <span style={{ width: 10, height: 10, borderRadius: 999, background: segment.color, display: "inline-block" }} />
                        <span>{segment.label}</span>
                      </div>
                      <small>{segment.percentage.toFixed(1)}% · {moneyFormatter.format(segment.value)}</small>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>

          <Card title="Top 10 gastos / recebimentos">
            <div style={{ display: "grid", gap: "0.8rem", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))" }}>
              <Card title="Top gastos">
                {analytics.top_expenses.length === 0 ? (
                  <EmptyState title="Sem gastos" description="Nenhum gasto encontrado nos filtros atuais." />
                ) : (
                  <div style={{ display: "grid", gap: "0.45rem" }}>
                    {analytics.top_expenses.map((item, index) => (
                      <div key={`${item.label}-${index}`} className="row" style={{ justifyContent: "space-between" }} title={item.label}>
                        <small>{index + 1}. {item.label}</small>
                        <strong>{moneyFormatter.format(toNumber(item.total))}</strong>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
              <Card title="Top recebimentos">
                {analytics.top_incomes.length === 0 ? (
                  <EmptyState title="Sem recebimentos" description="Nenhum recebimento encontrado nos filtros atuais." />
                ) : (
                  <div style={{ display: "grid", gap: "0.45rem" }}>
                    {analytics.top_incomes.map((item, index) => (
                      <div key={`${item.label}-${index}`} className="row" style={{ justifyContent: "space-between" }} title={item.label}>
                        <small>{index + 1}. {item.label}</small>
                        <strong>{moneyFormatter.format(toNumber(item.total))}</strong>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          </Card>
        </div>
      )}
      <ToastHost items={toasts} />
    </>
  );
}
