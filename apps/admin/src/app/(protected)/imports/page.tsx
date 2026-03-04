"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "@fin/ui";
import type { StatementImportSummary } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

function formatElapsed(startedAt?: string, finishedAt?: string): string {
  if (!startedAt) return "-";
  const start = new Date(startedAt).getTime();
  const end = finishedAt ? new Date(finishedAt).getTime() : Date.now();
  if (Number.isNaN(start) || Number.isNaN(end)) return "-";
  const totalSeconds = Math.max(0, Math.round((end - start) / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}m ${seconds}s`;
}

export default function AdminImportsPage() {
  const router = useRouter();
  const [items, setItems] = useState<StatementImportSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const run = async () => {
      const response = await api.adminListImports({ token });
      setItems(response.items);
    };

    void run()
      .catch((error) => setToasts([{ id: toastId, message: `Erro ao carregar imports: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, [router, toastId]);

  async function handleReprocess(importId: string) {
    const token = getToken();
    if (!token) return;

    try {
      const response = await api.adminReprocessImport(importId, { token });
      setToasts([{ id: toastId, message: response.message }]);
      const updated = await api.adminListImports({ token });
      setItems(updated.items);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao reprocessar: ${String(error)}` }]);
    }
  }

  return (
    <main>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h1>Admin • Importações</h1>
        <Button variant="ghost" onClick={() => router.push("/overview")}>Voltar overview</Button>
      </div>

      <Card title="Operação de importações">
        {loading ? (
          <Skeleton height={24} />
        ) : items.length === 0 ? (
          <EmptyState title="Sem importações" description="Nenhuma importação registrada para o tenant." />
        ) : (
          <div style={{ display: "grid", gap: "0.7rem" }}>
            {items.map((item) => (
              <Card key={item.id} title={`${item.method.toUpperCase()} • ${item.bank_name ?? "Banco n/d"}`}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <Chip tone={item.status === "DONE" ? "entry" : item.status === "FAILED" ? "exit" : "pending"}>{item.status}</Chip>
                  <small>{new Date(item.updated_at).toLocaleString("pt-BR")}</small>
                </div>
                <p style={{ marginBottom: 6 }}><strong>S3:</strong> {item.s3_key}</p>
                <p style={{ marginBottom: 6 }}><strong>Erro:</strong> {item.error_message ?? "-"}</p>
                <p style={{ marginBottom: 6 }}><strong>Logs:</strong> {(item.logs ?? []).join(" • ") || "Sem logs"}</p>
                <p style={{ marginBottom: 6 }}><strong>Tempo:</strong> {formatElapsed(item.started_at, item.finished_at)}</p>
                <div className="row">
                  <Button variant="ghost" onClick={() => router.push(`/imports/${item.id}`)}>Detalhe</Button>
                  <Button variant="warning" onClick={() => handleReprocess(item.id)}>Reprocessar</Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </Card>
      <ToastHost items={toasts} />
    </main>
  );
}
