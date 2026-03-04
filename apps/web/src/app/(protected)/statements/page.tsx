"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";
import type { StatementImportSummary } from "@fin/contracts";

export default function StatementsPage() {
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState<StatementImportSummary[]>([]);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function load() {
    const token = getToken();
    if (!token) return;
    const response = await api.listImports({ token });
    setItems(response.items);
  }

  useEffect(() => {
    load()
      .catch((error) => setToasts([{ id: toastId, message: `Falha ao carregar extratos: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, []);

  async function handleDelete(item: StatementImportSummary) {
    const token = getToken();
    if (!token) return;

    try {
      await api.deleteImport(item.id, { token });
      await load();
      setToasts([{ id: toastId, message: "Extrato excluído" }]);
    } catch (error) {
      const message = String(error);
      if (message.includes("force=true")) {
        const confirmed = window.confirm("Há lançamentos já salvos para este extrato. Excluir mesmo assim (somente dados não salvos serão removidos)?");
        if (!confirmed) return;
        await api.deleteImport(item.id, { token, force: true });
        await load();
        setToasts([{ id: toastId, message: "Extrato excluído com confirmação de impacto" }]);
      } else {
        setToasts([{ id: toastId, message: `Falha ao excluir: ${message}` }]);
      }
    }
  }

  return (
    <>
      <PageHeader title="Extratos Importados" subtitle="Acompanhe período, status, quantidade e logs do processamento" />

      {loading ? (
        <div style={{ display: "grid", gap: "0.7rem" }}>
          <Skeleton height={96} />
          <Skeleton height={96} />
        </div>
      ) : items.length === 0 ? (
        <Card>
          <EmptyState title="Sem extratos" description="Importe arquivos em OFX, CSV ou PDF para começar." />
        </Card>
      ) : (
        <div style={{ display: "grid", gap: "0.7rem" }}>
          {items.map((item) => (
            <Card key={item.id} title={`${item.bank_name ?? "Banco não informado"} • ${item.method.toUpperCase()}`}>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <Chip tone={item.status === "DONE" ? "entry" : item.status === "FAILED" ? "exit" : "pending"}>{item.status}</Chip>
                <small>{new Date(item.created_at).toLocaleString("pt-BR")}</small>
              </div>
              <p><strong>Período:</strong> {item.period_start ? new Date(item.period_start).toLocaleDateString("pt-BR") : "n/d"} até {item.period_end ? new Date(item.period_end).toLocaleDateString("pt-BR") : "n/d"}</p>
              <p><strong>Lançamentos/logs:</strong> {(item.logs ?? []).join(" • ") || "Sem logs"}</p>
              {item.error_message ? <p style={{ color: "#dc2626" }}><strong>Erro:</strong> {item.error_message}</p> : null}
              <div className="row">
                <Button variant="danger" onClick={() => void handleDelete(item)}>Excluir</Button>
              </div>
            </Card>
          ))}
        </div>
      )}
      <ToastHost items={toasts} />
    </>
  );
}
