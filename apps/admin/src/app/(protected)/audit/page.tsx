"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, EmptyState, Skeleton, ToastHost, type ToastItem } from "@fin/ui";
import { clearToken, getToken } from "../../../components/session";

type AuditLog = {
  id: string;
  actor_user_id: string | null;
  tenant_id: string | null;
  route: string;
  method: string;
  status_code: number;
  event_type: string | null;
  payload_json: Record<string, unknown> | null;
  created_at: string;
};

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function AdminAuditPage() {
  const router = useRouter();
  const toastId = useMemo(() => crypto.randomUUID(), []);
  const [loading, setLoading] = useState(true);
  const [actionFilter, setActionFilter] = useState("");
  const [items, setItems] = useState<AuditLog[]>([]);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(50);
  const [total, setTotal] = useState(0);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  async function request<T>(path: string): Promise<T> {
    const token = getToken();
    if (!token) {
      clearToken();
      router.push("/login");
      throw new Error("Sem sessão");
    }
    const response = await fetch(`${API_BASE}${path}`, {
      headers: {
        Authorization: `Bearer ${token}`,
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

  async function loadAudit(filter = "", nextPage = page) {
    const params = new URLSearchParams({ page: String(nextPage), page_size: String(pageSize) });
    if (filter.trim()) params.set("action", filter.trim());
    const payload = await request<{ items: AuditLog[]; page: number; page_size: number; total: number }>(`/admin/audit?${params.toString()}`);
    setItems(payload.items);
    setPage(payload.page);
    setTotal(payload.total);
  }

  useEffect(() => {
    loadAudit()
      .catch((error: unknown) => setToasts([{ id: toastId, message: `Erro auditoria: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, [toastId]);

  return (
    <main>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h1>Auditoria Operacional</h1>
        <div className="row">
          <Button variant="ghost" onClick={() => router.push("/overview")}>Overview</Button>
          <Button variant="ghost" onClick={() => router.push("/users")}>Usuários</Button>
          <Button variant="ghost" onClick={() => router.push("/support")}>Suporte</Button>
        </div>
      </div>

      <Card title="Filtro">
        <div className="row" style={{ gap: "0.6rem" }}>
          <input value={actionFilter} onChange={(event) => setActionFilter(event.target.value)} placeholder="ex: admin.users" />
          <Button
            onClick={() => {
              setLoading(true);
              loadAudit(actionFilter, 1)
                .catch((error: unknown) => setToasts([{ id: crypto.randomUUID(), message: `Erro busca: ${String(error)}` }]))
                .finally(() => setLoading(false));
            }}
          >
            Aplicar
          </Button>
        </div>
      </Card>

      <Card title="Eventos">
        {loading ? (
          <Skeleton height={22} />
        ) : items.length === 0 ? (
          <EmptyState title="Sem eventos" description="Nenhum evento de auditoria para o filtro atual." />
        ) : (
          <table className="fin-table">
            <thead>
              <tr>
                <th>Quando</th>
                <th>Ação</th>
                <th>Ator</th>
                <th>Recurso</th>
                <th>Payload</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>{new Date(item.created_at).toLocaleString("pt-BR")}</td>
                  <td>{item.event_type ?? "-"}</td>
                  <td>{item.actor_user_id ?? "-"}</td>
                  <td>{item.route}</td>
                  <td>{JSON.stringify(item.payload_json ?? {})}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {!loading && items.length > 0 ? (
          <div className="row" style={{ justifyContent: "space-between", marginTop: "0.8rem" }}>
            <small>Mostrando {(page - 1) * pageSize + 1}-{Math.min(page * pageSize, total)} de {total}</small>
            <div className="row" style={{ gap: "0.5rem" }}>
              <Button variant="ghost" disabled={page <= 1} onClick={() => {
                setLoading(true);
                loadAudit(actionFilter, page - 1).finally(() => setLoading(false));
              }}>Anterior</Button>
              <Button variant="ghost" disabled={page * pageSize >= total} onClick={() => {
                setLoading(true);
                loadAudit(actionFilter, page + 1).finally(() => setLoading(false));
              }}>Próxima</Button>
            </div>
          </div>
        ) : null}
      </Card>

      <ToastHost items={toasts} />
    </main>
  );
}
