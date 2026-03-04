"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";
import type { BillingEventItem, BillingOverviewResponse, PlanCode } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

const moneyFormatter = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export default function PaymentsPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState<BillingOverviewResponse | null>(null);
  const [events, setEvents] = useState<BillingEventItem[]>([]);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function loadData() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const [overviewResponse, eventsResponse] = await Promise.all([
      api.billingOverview({ token }),
      api.billingEvents({ token }),
    ]);
    setOverview(overviewResponse);
    setEvents(eventsResponse.items);
  }

  useEffect(() => {
    void loadData()
      .catch((error) => {
        setToasts([{ id: toastId, message: `Falha ao carregar billing: ${String(error)}` }]);
      })
      .finally(() => setLoading(false));
  }, [toastId]);

  async function handleSelectPlan(planCode: PlanCode) {
    const token = getToken();
    if (!token) return;

    try {
      const response = await api.billingCheckout({ plan_code: planCode }, { token });
      setToasts([{ id: toastId, message: "Checkout criado. Redirecionando..." }]);
      window.location.href = response.checkout_url;
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao criar checkout: ${String(error)}` }]);
    }
  }

  return (
    <>
      <PageHeader
        title="Pagamentos / Plano"
        subtitle="Gerencie assinatura, histórico de cobrança e upgrade de recursos"
      />

      {loading ? (
        <div style={{ display: "grid", gap: "0.8rem" }}>
          <Skeleton height={120} />
          <Skeleton height={120} />
        </div>
      ) : overview == null ? (
        <Card title="Plano">
          <EmptyState title="Sem dados" description="Não foi possível carregar os dados de assinatura." />
        </Card>
      ) : (
        <>
          <Card title="Assinatura atual">
            <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
              <Chip tone="info">Plano: {overview.subscription.plan_code}</Chip>
              <Chip tone={overview.subscription.status === "active" ? "entry" : overview.subscription.status === "past_due" ? "pending" : "exit"}>
                Status: {overview.subscription.status}
              </Chip>
            </div>
            <p style={{ marginTop: 8 }}>
              Limites: {overview.subscription.limits.imports_per_month} importações/mês • {overview.subscription.limits.max_accounts} contas • {overview.subscription.limits.max_rules} regras
            </p>
            <p>
              Uso: {overview.subscription.usage.imports_this_month} importações • {overview.subscription.usage.accounts_count} contas • {overview.subscription.usage.rules_count} regras
            </p>
            {overview.subscription.grace_until ? <p>Carência até: {new Date(overview.subscription.grace_until).toLocaleString("pt-BR")}</p> : null}
          </Card>

          <Card title="Troca de plano">
            <div style={{ display: "grid", gap: "0.7rem" }}>
              {overview.plans.map((plan) => (
                <Card key={plan.code} title={plan.name}>
                  <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                    <strong>{moneyFormatter.format(Number(plan.price_monthly))}/mês</strong>
                    <Button onClick={() => handleSelectPlan(plan.code)}>Assinar {plan.name}</Button>
                  </div>
                  <small>
                    {plan.limits.imports_per_month} importações/mês • {plan.limits.max_accounts} contas • {plan.limits.max_rules} regras
                  </small>
                </Card>
              ))}
            </div>
          </Card>

          <Card title="Histórico de eventos">
            {events.length === 0 ? (
              <EmptyState title="Sem eventos" description="Os eventos de cobrança aparecerão aqui." />
            ) : (
              <div style={{ display: "grid", gap: "0.7rem" }}>
                {events.map((event) => (
                  <Card key={event.id} title={`${event.event_type} • ${event.status}`}>
                    <small>{new Date(event.created_at).toLocaleString("pt-BR")}</small>
                    <p>Evento externo: {event.external_event_id}</p>
                    <p>Reprocessamentos: {event.reprocess_count}</p>
                    {event.error_message ? <p>Erro: {event.error_message}</p> : null}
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
