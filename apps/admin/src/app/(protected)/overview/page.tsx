"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "@fin/ui";
import type { AdminOverviewResponse } from "@fin/contracts";
import { api } from "../../../components/api";
import { clearToken, getToken } from "../../../components/session";

type AdminOverviewExtended = AdminOverviewResponse & {
  imports_failed?: number;
  tickets_open?: number;
  subscriptions_past_due?: number;
  risk_alerts?: string[];
};

const EMPTY_OVERVIEW: AdminOverviewExtended = {
  users: 0,
  tenants: 0,
  active_sessions: 0,
  imports_pending: 0,
  imports_failed: 0,
  tickets_open: 0,
  subscriptions_past_due: 0,
  risk_alerts: [],
};

export default function AdminOverviewPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState<AdminOverviewExtended>(EMPTY_OVERVIEW);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    api
      .adminOverview({ token })
      .then((payload: AdminOverviewResponse) => setData(payload as AdminOverviewExtended))
      .catch((error: unknown) => {
        setToasts([{ id: toastId, message: `Erro overview: ${String(error)}` }]);
        clearToken();
        router.push("/login");
      })
      .finally(() => setLoading(false));
  }, [router, toastId]);

  async function handleLogout() {
    const token = getToken();
    if (token) {
      await api.logout({ token });
    }
    clearToken();
    router.push("/login");
  }

  return (
    <main>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h1>Overview Admin</h1>
        <div className="row">
          <Button variant="warning" onClick={() => router.push("/imports")}>Operar imports</Button>
          <Button variant="ghost" onClick={() => router.push("/billing")}>Billing/Webhooks</Button>
          <Button variant="ghost" onClick={() => router.push("/users")}>Usuários</Button>
          <Button variant="ghost" onClick={() => router.push("/support")}>Suporte</Button>
          <Button variant="ghost" onClick={() => router.push("/audit")}>Auditoria</Button>
          <Button variant="ghost" onClick={handleLogout}>Sair</Button>
        </div>
      </div>

      <div style={{ display: "grid", gap: "0.8rem", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))" }}>
        <Card title="Usuários">{loading ? <Skeleton height={20} /> : <Chip tone="info">{data.users}</Chip>}</Card>
        <Card title="Tenants">{loading ? <Skeleton height={20} /> : <Chip tone="info">{data.tenants}</Chip>}</Card>
        <Card title="Sessões">{loading ? <Skeleton height={20} /> : <Chip tone="entry">{data.active_sessions}</Chip>}</Card>
        <Card title="Imports pendentes">{loading ? <Skeleton height={20} /> : <Chip tone="pending">{data.imports_pending}</Chip>}</Card>
        <Card title="Imports com falha">{loading ? <Skeleton height={20} /> : <Chip tone="exit">{data.imports_failed ?? 0}</Chip>}</Card>
        <Card title="Tickets abertos">{loading ? <Skeleton height={20} /> : <Chip tone="pending">{data.tickets_open ?? 0}</Chip>}</Card>
        <Card title="Assinaturas em risco">{loading ? <Skeleton height={20} /> : <Chip tone="exit">{data.subscriptions_past_due ?? 0}</Chip>}</Card>
      </div>

      <Card title="Alertas de risco">
        {loading ? (
          <Skeleton height={20} />
        ) : (data.risk_alerts ?? []).length === 0 ? (
          <EmptyState title="Sem alertas críticos" description="Nenhum risco operacional detectado agora." />
        ) : (
          <ul>
            {(data.risk_alerts ?? []).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        )}
      </Card>
      <ToastHost items={toasts} />
    </main>
  );
}
