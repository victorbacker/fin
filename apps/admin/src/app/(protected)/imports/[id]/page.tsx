"use client";

import { useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { Button, Card, Chip, Skeleton, ToastHost, type ToastItem } from "@fin/ui";
import type { StatementImportSummary } from "@fin/contracts";
import { api } from "../../../../components/api";
import { getToken } from "../../../../components/session";

export default function AdminImportDetailPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const [item, setItem] = useState<StatementImportSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    void api
      .adminGetImport(params.id, { token })
      .then(setItem)
      .catch((error) => setToasts([{ id: toastId, message: `Falha no detalhe: ${String(error)}` }]))
      .finally(() => setLoading(false));
  }, [params.id, router, toastId]);

  return (
    <main>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h1>Detalhe da importação</h1>
        <Button variant="ghost" onClick={() => router.push("/imports")}>Voltar</Button>
      </div>

      <Card title="Informações gerais">
        {loading ? (
          <Skeleton height={24} />
        ) : item ? (
          <>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <Chip tone={item.status === "DONE" ? "entry" : item.status === "FAILED" ? "exit" : "pending"}>{item.status}</Chip>
              <small>{new Date(item.updated_at).toLocaleString("pt-BR")}</small>
            </div>
            <p><strong>ID:</strong> {item.id}</p>
            <p><strong>Arquivo:</strong> {item.s3_key}</p>
            <p><strong>Método:</strong> {item.method.toUpperCase()}</p>
            <p><strong>Erro técnico:</strong> {item.error_message ?? "-"}</p>
            <p><strong>Logs amigáveis:</strong></p>
            <ul>
              {(item.logs ?? []).map((line) => <li key={line}>{line}</li>)}
            </ul>
          </>
        ) : (
          <p>Importação não encontrada.</p>
        )}
      </Card>
      <ToastHost items={toasts} />
    </main>
  );
}
