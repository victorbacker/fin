"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "@fin/ui";
import type { BillingEventItem } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

export default function AdminBillingPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [timeline, setTimeline] = useState<BillingEventItem[]>([]);
  const [webhooks, setWebhooks] = useState<BillingEventItem[]>([]);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function loadData() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const [timelineResponse, webhooksResponse] = await Promise.all([
      api.adminBillingSubscriptions({ token }),
      api.adminBillingWebhooks({ token }),
    ]);
    setTimeline(timelineResponse.items);
    setWebhooks(webhooksResponse.items);
  }

  useEffect(() => {
    void loadData()
      .catch((error) => setToasts([{ id: toastId, message: `Erro ao carregar billing admin: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, [toastId]);

  async function handleReprocessWebhook(eventId: string) {
    const token = getToken();
    if (!token) return;

    try {
      const response = await api.adminBillingReprocessWebhook(eventId, { token });
      setToasts([{ id: toastId, message: response.message }]);
      await loadData();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao reprocessar webhook: ${String(error)}` }]);
    }
  }

  return (
    <main>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h1>Admin • Billing</h1>
        <div className="row">
          <Button variant="ghost" onClick={() => router.push("/overview")}>Overview</Button>
          <Button variant="ghost" onClick={() => router.push("/imports")}>Importações</Button>
        </div>
      </div>

      {loading ? (
        <div style={{ display: "grid", gap: "0.8rem" }}>
          <Skeleton height={120} />
          <Skeleton height={120} />
        </div>
      ) : (
        <>
          <Card title="Assinaturas • Timeline de eventos">
            {timeline.length === 0 ? (
              <EmptyState title="Sem eventos" description="Nenhuma assinatura teve eventos ainda." />
            ) : (
              <div style={{ display: "grid", gap: "0.7rem" }}>
                {timeline.map((event) => (
                  <Card key={event.id} title={`${event.event_type} • ${event.status}`}>
                    <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                      <Chip tone={event.status === "processed" ? "entry" : event.status === "failed" ? "exit" : "pending"}>{event.status}</Chip>
                      <small>{new Date(event.created_at).toLocaleString("pt-BR")}</small>
                    </div>
                    <p>event_id: {event.external_event_id}</p>
                    <p>reprocess: {event.reprocess_count}</p>
                  </Card>
                ))}
              </div>
            )}
          </Card>

          <Card title="Webhooks (falhas e reprocessamento)">
            {webhooks.length === 0 ? (
              <EmptyState title="Sem webhooks" description="Não há webhooks registrados." />
            ) : (
              <div style={{ display: "grid", gap: "0.7rem" }}>
                {webhooks.map((event) => (
                  <Card key={event.id} title={`${event.event_type} • ${event.status}`}>
                    <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                      <small>{new Date(event.created_at).toLocaleString("pt-BR")}</small>
                      <Button variant="warning" onClick={() => void handleReprocessWebhook(event.id)}>Reprocessar</Button>
                    </div>
                    {event.error_message ? <p>Erro: {event.error_message}</p> : <p>Sem erro registrado</p>}
                  </Card>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
      <ToastHost items={toasts} />
    </main>
  );
}
