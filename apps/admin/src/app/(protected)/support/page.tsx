"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "@fin/ui";
import { clearToken, getToken } from "../../../components/session";

type TicketStatus = "open" | "pending" | "resolved" | "closed";

type Ticket = {
  id: string;
  tenant_id: string;
  user_id: string;
  assigned_admin_id: string | null;
  status: TicketStatus;
  subject: string;
  latest_message: string | null;
  created_at: string;
  updated_at: string;
};

type Message = {
  id: string;
  ticket_id: string;
  author_user_id: string;
  author_role: string;
  message: string;
  internal_only: boolean;
  created_at: string;
};

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function AdminSupportPage() {
  const router = useRouter();
  const toastId = useMemo(() => crypto.randomUUID(), []);
  const [loading, setLoading] = useState(true);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(30);
  const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState<Ticket | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [reply, setReply] = useState("");
  const [sendingReply, setSendingReply] = useState(false);
  const [busyTicketId, setBusyTicketId] = useState<string | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    const token = getToken();
    if (!token) {
      clearToken();
      router.push("/login");
      throw new Error("Sem sessão");
    }
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
        ...(init?.headers ?? {}),
      },
    });
    if (!response.ok) {
      const text = await response.text();
      if (response.status === 401 || response.status === 403) {
        clearToken();
        router.push("/login");
      }
      throw new Error(text || "Erro na API");
    }
    return (await response.json()) as T;
  }

  async function loadTickets(nextPage = page) {
    const payload = await request<{ items: Ticket[]; page: number; page_size: number; total: number }>(
      `/admin/support/tickets?page=${nextPage}&page_size=${pageSize}`,
    );
    setTickets(payload.items);
    setPage(payload.page);
    setTotal(payload.total);
  }

  async function openTicket(ticket: Ticket) {
    setSelected(ticket);
    const payload = await request<{ items: Message[] }>(`/admin/support/tickets/${ticket.id}/messages`);
    setMessages(payload.items);
  }

  async function patchStatus(ticketId: string, status: TicketStatus) {
    setBusyTicketId(ticketId);
    try {
      await request<{ message: string }>(`/admin/support/tickets/${ticketId}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      await loadTickets(page);
      if (selected?.id === ticketId) {
        const updated = tickets.find((item) => item.id === ticketId);
        if (updated) setSelected({ ...updated, status });
      }
    } finally {
      setBusyTicketId(null);
    }
  }

  async function sendReply() {
    if (!selected || !reply.trim()) return;
    setSendingReply(true);
    try {
      await request<{ message: string }>(`/admin/support/tickets/${selected.id}/messages`, {
        method: "POST",
        body: JSON.stringify({ message: reply, internal_only: false }),
      });
      setReply("");
      await openTicket(selected);
      await loadTickets(page);
    } finally {
      setSendingReply(false);
    }
  }

  useEffect(() => {
    loadTickets()
      .catch((error: unknown) => setToasts([{ id: toastId, message: `Erro suporte: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, [toastId]);

  return (
    <main>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h1>Suporte (Fila + Histórico)</h1>
        <div className="row">
          <Button variant="ghost" onClick={() => router.push("/overview")}>Overview</Button>
          <Button variant="ghost" onClick={() => router.push("/users")}>Usuários</Button>
          <Button variant="ghost" onClick={() => router.push("/audit")}>Auditoria</Button>
        </div>
      </div>

      <Card title="Fila de tickets">
        {loading ? (
          <Skeleton height={22} />
        ) : tickets.length === 0 ? (
          <EmptyState title="Sem tickets" description="Não há chamados no momento." />
        ) : (
          <table className="fin-table">
            <thead>
              <tr>
                <th>Assunto</th>
                <th>Status</th>
                <th>Última mensagem</th>
                <th>Ações</th>
              </tr>
            </thead>
            <tbody>
              {tickets.map((ticket) => (
                <tr key={ticket.id}>
                  <td>{ticket.subject}</td>
                  <td>
                    {ticket.status === "open" && <Chip tone="pending">open</Chip>}
                    {ticket.status === "pending" && <Chip tone="info">pending</Chip>}
                    {ticket.status === "resolved" && <Chip tone="entry">resolved</Chip>}
                    {ticket.status === "closed" && <Chip tone="exit">closed</Chip>}
                  </td>
                  <td>{ticket.latest_message ?? "-"}</td>
                  <td>
                    <div className="row" style={{ gap: "0.4rem" }}>
                      <Button variant="ghost" onClick={() => openTicket(ticket)}>Abrir</Button>
                      <Button variant="success" loading={busyTicketId === ticket.id} onClick={() => patchStatus(ticket.id, "resolved")}>Resolver</Button>
                      <Button variant="danger" loading={busyTicketId === ticket.id} onClick={() => patchStatus(ticket.id, "closed")}>Fechar</Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {!loading && tickets.length > 0 ? (
          <div className="row" style={{ justifyContent: "space-between", marginTop: "0.8rem" }}>
            <small>Mostrando {(page - 1) * pageSize + 1}-{Math.min(page * pageSize, total)} de {total}</small>
            <div className="row" style={{ gap: "0.5rem" }}>
              <Button variant="ghost" disabled={page <= 1} onClick={() => {
                setLoading(true);
                loadTickets(page - 1).finally(() => setLoading(false));
              }}>Anterior</Button>
              <Button variant="ghost" disabled={page * pageSize >= total} onClick={() => {
                setLoading(true);
                loadTickets(page + 1).finally(() => setLoading(false));
              }}>Próxima</Button>
            </div>
          </div>
        ) : null}
      </Card>

      <Card title="Chat do ticket">
        {!selected ? (
          <EmptyState title="Selecione um ticket" description="Abra um ticket para ver e responder o histórico." />
        ) : (
          <div>
            <p><strong>Ticket:</strong> {selected.subject}</p>
            <div style={{ display: "grid", gap: "0.6rem" }}>
              {messages.map((item) => (
                <div key={item.id} className="fin-card" style={{ margin: 0 }}>
                  <strong>{item.author_role}</strong>
                  <p style={{ margin: "0.2rem 0" }}>{item.message}</p>
                  <small>{new Date(item.created_at).toLocaleString("pt-BR")}</small>
                </div>
              ))}
            </div>
            <div className="row" style={{ marginTop: "0.8rem", gap: "0.6rem" }}>
              <input value={reply} onChange={(event) => setReply(event.target.value)} placeholder="Responder ticket" />
              <Button loading={sendingReply} onClick={sendReply}>Enviar</Button>
            </div>
          </div>
        )}
      </Card>

      <ToastHost items={toasts} />
    </main>
  );
}
