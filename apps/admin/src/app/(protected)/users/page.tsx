"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "@fin/ui";
import { clearToken, getToken } from "../../../components/session";

type AdminUserItem = {
  id: string;
  tenant_id: string;
  email_masked: string;
  full_name: string;
  role: string;
  is_suspended: boolean;
  created_at: string;
};

type AdminUserDetail = {
  id: string;
  tenant_id: string;
  email_masked: string;
  email: string | null;
  full_name: string;
  role: string;
  is_suspended: boolean;
  suspended_reason: string | null;
  suspended_at: string | null;
  created_at: string;
  last_login_at: string | null;
};

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function AdminUsersPage() {
  const router = useRouter();
  const toastId = useMemo(() => crypto.randomUUID(), []);

  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<AdminUserItem[]>([]);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(20);
  const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState<AdminUserDetail | null>(null);
  const [sensitiveReason, setSensitiveReason] = useState("");
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [busyUserId, setBusyUserId] = useState<string | null>(null);
  const [grantingAccess, setGrantingAccess] = useState(false);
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
      throw new Error(text || "Erro de requisição");
    }
    return (await response.json()) as T;
  }

  async function loadUsers(search = "", nextPage = page) {
    const params = new URLSearchParams({ page: String(nextPage), page_size: String(pageSize) });
    if (search.trim()) params.set("q", search.trim());
    const payload = await request<{ items: AdminUserItem[]; page: number; page_size: number; total: number }>(`/admin/users?${params.toString()}`);
    setItems(payload.items);
    setPage(payload.page);
    setTotal(payload.total);
  }

  async function loadDetail(id: string, token?: string | null) {
    const suffix = token ? `?access_token=${encodeURIComponent(token)}` : "";
    const detail = await request<AdminUserDetail>(`/admin/users/${id}${suffix}`);
    setSelected(detail);
  }

  useEffect(() => {
    loadUsers()
      .catch((error: unknown) => setToasts([{ id: toastId, message: `Erro usuários: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, [toastId]);

  async function suspend(userId: string) {
    setBusyUserId(userId);
    try {
      await request<{ message: string }>(`/admin/users/${userId}/suspend`, {
        method: "POST",
        body: JSON.stringify({ reason: "Violação de política operacional" }),
      });
      await loadUsers(query, page);
      if (selected?.id === userId) await loadDetail(userId, accessToken);
    } finally {
      setBusyUserId(null);
    }
  }

  async function reactivate(userId: string) {
    setBusyUserId(userId);
    try {
      await request<{ message: string }>(`/admin/users/${userId}/reactivate`, { method: "POST" });
      await loadUsers(query, page);
      if (selected?.id === userId) await loadDetail(userId, accessToken);
    } finally {
      setBusyUserId(null);
    }
  }

  async function grantAccess() {
    if (!selected) return;
    if (!sensitiveReason.trim()) {
      setToasts([{ id: crypto.randomUUID(), message: "Informe motivo para acesso sensível." }]);
      return;
    }
    setGrantingAccess(true);
    try {
      const payload = await request<{ token: string; expires_at: string }>("/admin/users/sensitive-access", {
        method: "POST",
        body: JSON.stringify({ user_id: selected.id, reason: sensitiveReason, minutes: 15 }),
      });
      setAccessToken(payload.token);
      await loadDetail(selected.id, payload.token);
      setToasts([{ id: crypto.randomUUID(), message: "Acesso sensível liberado por 15 minutos." }]);
    } finally {
      setGrantingAccess(false);
    }
  }

  return (
    <main>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h1>Usuários (Backoffice)</h1>
        <div className="row">
          <Button variant="ghost" onClick={() => router.push("/overview")}>Overview</Button>
          <Button variant="ghost" onClick={() => router.push("/support")}>Suporte</Button>
          <Button variant="ghost" onClick={() => router.push("/audit")}>Auditoria</Button>
        </div>
      </div>

      <Card title="Busca de usuários">
        <div className="row" style={{ gap: "0.6rem" }}>
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="email ou nome" />
          <Button
            onClick={() => {
              setLoading(true);
              loadUsers(query, 1)
                .catch((error: unknown) => setToasts([{ id: crypto.randomUUID(), message: `Erro busca: ${String(error)}` }]))
                .finally(() => setLoading(false));
            }}
          >
            Buscar
          </Button>
        </div>
      </Card>

      <Card title="Lista">
        {loading ? (
          <Skeleton height={22} />
        ) : items.length === 0 ? (
          <EmptyState title="Nenhum usuário" description="Ajuste o filtro para localizar registros." />
        ) : (
          <table className="fin-table">
            <thead>
              <tr>
                <th>Nome</th>
                <th>E-mail (mascarado)</th>
                <th>Role</th>
                <th>Status</th>
                <th>Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.map((user) => (
                <tr key={user.id}>
                  <td>{user.full_name}</td>
                  <td>{user.email_masked}</td>
                  <td>{user.role}</td>
                  <td>{user.is_suspended ? <Chip tone="exit">Suspenso</Chip> : <Chip tone="entry">Ativo</Chip>}</td>
                  <td>
                    <div className="row" style={{ gap: "0.4rem" }}>
                      <Button variant="ghost" onClick={() => loadDetail(user.id, accessToken)}>Detalhe</Button>
                      {user.is_suspended ? (
                        <Button variant="success" loading={busyUserId === user.id} onClick={() => reactivate(user.id)}>Reativar</Button>
                      ) : (
                        <Button variant="danger" loading={busyUserId === user.id} onClick={() => suspend(user.id)}>Suspender</Button>
                      )}
                    </div>
                  </td>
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
                loadUsers(query, page - 1).finally(() => setLoading(false));
              }}>Anterior</Button>
              <Button variant="ghost" disabled={page * pageSize >= total} onClick={() => {
                setLoading(true);
                loadUsers(query, page + 1).finally(() => setLoading(false));
              }}>Próxima</Button>
            </div>
          </div>
        ) : null}
      </Card>

      <Card title="Detalhe + acesso sensível">
        {!selected ? (
          <EmptyState title="Selecione um usuário" description="Clique em Detalhe para abrir dados completos." />
        ) : (
          <div>
            <p><strong>Nome:</strong> {selected.full_name}</p>
            <p><strong>E-mail mascarado:</strong> {selected.email_masked}</p>
            <p><strong>E-mail real:</strong> {selected.email ?? "bloqueado (solicite acesso)"}</p>
            <p><strong>Suspensão:</strong> {selected.is_suspended ? "Sim" : "Não"}</p>
            <p><strong>Último login:</strong> {selected.last_login_at ?? "-"}</p>
            <div className="row" style={{ gap: "0.6rem" }}>
              <input
                value={sensitiveReason}
                onChange={(event) => setSensitiveReason(event.target.value)}
                placeholder="Motivo do acesso temporário"
              />
              <Button variant="warning" loading={grantingAccess} onClick={grantAccess}>Liberar 15min</Button>
            </div>
          </div>
        )}
      </Card>

      <ToastHost items={toasts} />
    </main>
  );
}
