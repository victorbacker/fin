"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, FilterBar, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";
import type { CategoryItem, LedgerDayItem } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

const moneyFormatter = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const dateFormatter = new Intl.DateTimeFormat("pt-BR", { dateStyle: "full", timeZone: "UTC" });

export default function LedgerPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [days, setDays] = useState<LedgerDayItem[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [expandedDays, setExpandedDays] = useState<Record<string, boolean>>({});
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [year, setYear] = useState("");
  const [month, setMonth] = useState("");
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

  async function loadLedger() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const response = await api.listLedgerDaily(
      {
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        year: year ? Number(year) : undefined,
        month: month ? Number(month) : undefined,
        bank_or_account: bankOrAccount || undefined,
        category_id: categoryId || undefined,
      },
      { token },
    );
    setDays(response.items);
  }

  useEffect(() => {
    void Promise.all([loadCategories(), loadLedger()])
      .catch((error) => {
        setToasts([{ id: toastId, message: `Falha ao carregar livro: ${String(error)}` }]);
        router.push("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  async function applyFilters() {
    try {
      setLoading(true);
      await loadLedger();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao filtrar livro: ${String(error)}` }]);
    } finally {
      setLoading(false);
    }
  }

  function clearFilters() {
    setStartDate("");
    setEndDate("");
    setYear("");
    setMonth("");
    setBankOrAccount("");
    setCategoryId("");
  }

  function toggleDay(dayKey: string) {
    setExpandedDays((prev) => ({ ...prev, [dayKey]: !prev[dayKey] }));
  }

  return (
    <>
      <PageHeader
        title="Saldos Contábeis"
        subtitle="Livro diário com agrupamento por data, saldo anterior e saldo atual"
      />

      <FilterBar>
        <input className="fin-input" type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} />
        <input className="fin-input" type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} />
        <input className="fin-input" placeholder="Ano" value={year} onChange={(event) => setYear(event.target.value)} />
        <input className="fin-input" placeholder="Mês" value={month} onChange={(event) => setMonth(event.target.value)} />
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
          <Skeleton height={120} />
          <Skeleton height={120} />
        </div>
      ) : days.length === 0 ? (
        <Card title="Livro">
          <EmptyState title="Sem lançamentos salvos" description="Classifique e salve lançamentos para montar os saldos contábeis." />
        </Card>
      ) : (
        <div style={{ display: "grid", gap: "0.8rem", marginTop: "0.8rem" }}>
          {days.map((day) => {
            const dayKey = day.date.slice(0, 10);
            const expanded = Boolean(expandedDays[dayKey]);
            return (
              <Card key={dayKey} title={dateFormatter.format(new Date(day.date))}>
                <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                  <Chip tone="info">{day.bank_or_account || "Conta não informada"}</Chip>
                  <Button variant="ghost" onClick={() => toggleDay(dayKey)}>{expanded ? "Ocultar" : "Ver detalhes"}</Button>
                </div>

                <div style={{ display: "grid", gap: "0.6rem", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", marginTop: "0.8rem" }}>
                  <Card title="Saldo anterior"><strong>{moneyFormatter.format(Number(day.previous_balance))}</strong></Card>
                  <Card title="Recebimentos"><strong style={{ color: "#86efac" }}>{moneyFormatter.format(Number(day.total_in))}</strong></Card>
                  <Card title="Pagamentos"><strong style={{ color: "#fca5a5" }}>{moneyFormatter.format(Number(day.total_out))}</strong></Card>
                  <Card title="Movimentação"><strong>{moneyFormatter.format(Number(day.movement))}</strong></Card>
                  <Card title="Saldo atual"><strong>{moneyFormatter.format(Number(day.current_balance))}</strong></Card>
                </div>

                {expanded ? (
                  <div style={{ display: "grid", gap: "0.6rem", marginTop: "0.8rem" }}>
                    {day.entries.map((entry) => (
                      <Card key={entry.id}>
                        <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                          <strong>{entry.description}</strong>
                          <strong style={{ color: entry.type === "in" ? "#86efac" : "#fca5a5" }}>
                            {moneyFormatter.format(Number(entry.amount))}
                          </strong>
                        </div>
                        <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                          <Chip tone="info">{entry.category_name || "Sem categoria"}</Chip>
                          <small>Origem: {entry.source === "manual" ? "manual" : "import"}</small>
                        </div>
                      </Card>
                    ))}
                  </div>
                ) : null}
              </Card>
            );
          })}
        </div>
      )}
      <ToastHost items={toasts} />
    </>
  );
}
