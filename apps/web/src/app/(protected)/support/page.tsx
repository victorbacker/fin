"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import type { SupportMessageItem, SupportTicketItem } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";

export default function SupportPage() {
  const [loading, setLoading] = useState(true);
  const [tickets, setTickets] = useState<SupportTicketItem[]>([]);
  const [activeTicket, setActiveTicket] = useState<SupportTicketItem | null>(null);
  const [messages, setMessages] = useState<SupportMessageItem[]>([]);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function loadTickets() {
    const token = getToken();
    if (!token) return;
    const response = await api.listSupportTickets({ token });
    setTickets(response.items);
    if (!activeTicket && response.items[0]) {
      setActiveTicket(response.items[0]);
    }
  }

  async function loadMessages(ticketId: string) {
    const token = getToken();
    if (!token) return;
    const response = await api.listSupportMessages(ticketId, { token });
    setMessages(response.items);
  }

  useEffect(() => {
    loadTickets()
      .catch((error) => setToasts([{ id: toastId, message: `Erro ao carregar suporte: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!activeTicket) return;
    loadMessages(activeTicket.id).catch((error) => {
      setToasts([{ id: toastId, message: `Erro ao carregar mensagens: ${String(error)}` }]);
    });
  }, [activeTicket?.id]);

  async function handleCreateTicket(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = getToken();
    if (!token) return;
    const form = new FormData(event.currentTarget);

    try {
      const created = await api.createSupportTicket(
        {
          subject: String(form.get("subject") ?? ""),
          message: String(form.get("message") ?? ""),
        },
        { token },
      );
      await loadTickets();
      setActiveTicket(created);
      await loadMessages(created.id);
      setToasts([{ id: toastId, message: "Ticket criado com sucesso" }]);
      (event.currentTarget as HTMLFormElement).reset();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao criar ticket: ${String(error)}` }]);
    }
  }

  async function handleSendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeTicket) return;
    const token = getToken();
    if (!token) return;
    const form = new FormData(event.currentTarget);

    try {
      await api.createSupportMessage(activeTicket.id, { message: String(form.get("message") ?? "") }, { token });
      await loadMessages(activeTicket.id);
      setToasts([{ id: toastId, message: "Mensagem enviada" }]);
      (event.currentTarget as HTMLFormElement).reset();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao enviar mensagem: ${String(error)}` }]);
    }
  }

  return (
    <>
      <PageHeader title="Suporte" subtitle="Abra tickets e acompanhe o histórico em um mini chat" />

      <div className="premium-grid-2">
        <Card title="Abrir novo ticket">
          <form className="form-grid" onSubmit={handleCreateTicket}>
            <input className="fin-input" name="subject" minLength={4} required placeholder="Assunto" />
            <textarea className="fin-input" name="message" minLength={4} required placeholder="Descreva seu problema" rows={5} />
            <Button type="submit">Abrir ticket</Button>
          </form>
        </Card>

        <Card title="Histórico de tickets">
          {loading ? (
            <div style={{ display: "grid", gap: "0.6rem" }}>
              <Skeleton height={70} />
              <Skeleton height={70} />
            </div>
          ) : tickets.length === 0 ? (
            <EmptyState title="Sem tickets" description="Quando você abrir um ticket, ele aparecerá aqui." />
          ) : (
            <div style={{ display: "grid", gap: "0.6rem" }}>
              {tickets.map((ticket) => (
                <Card key={ticket.id} title={ticket.subject}>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <Chip tone={ticket.status === "resolved" ? "entry" : ticket.status === "open" ? "pending" : "info"}>{ticket.status}</Chip>
                    <Button variant="ghost" onClick={() => setActiveTicket(ticket)}>Abrir</Button>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card title={activeTicket ? `Conversa: ${activeTicket.subject}` : "Conversa"}>
        {!activeTicket ? (
          <EmptyState title="Selecione um ticket" description="Escolha um ticket ao lado para visualizar mensagens." />
        ) : (
          <>
            <div style={{ display: "grid", gap: "0.5rem", marginBottom: "0.8rem" }}>
              {messages.map((message) => (
                <Card key={message.id}>
                  <small>{new Date(message.created_at).toLocaleString("pt-BR")}</small>
                  <p style={{ margin: "0.3rem 0 0" }}>{message.message}</p>
                </Card>
              ))}
            </div>
            <form className="row" onSubmit={handleSendMessage}>
              <input className="fin-input" name="message" placeholder="Escreva uma resposta" required minLength={1} />
              <Button type="submit">Enviar</Button>
            </form>
          </>
        )}
      </Card>

      <ToastHost items={toasts} />
    </>
  );
}
