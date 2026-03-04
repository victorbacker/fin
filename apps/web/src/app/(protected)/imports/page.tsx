"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader, Surface } from "../../../components/ui-kit";
import type { StatementImportSummary } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

function detectMethod(filename: string): "csv" | "ofx" | "pdf" {
  const lower = filename.toLowerCase();
  if (lower.endsWith(".ofx")) return "ofx";
  if (lower.endsWith(".pdf")) return "pdf";
  return "csv";
}

async function fileHash(file: File): Promise<string> {
  const buffer = await file.arrayBuffer();
  const digest = await crypto.subtle.digest("SHA-256", buffer);
  return Array.from(new Uint8Array(digest)).map((x) => x.toString(16).padStart(2, "0")).join("");
}

export default function ImportsPage() {
  const router = useRouter();
  const [imports, setImports] = useState<StatementImportSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [method, setMethod] = useState<"csv" | "ofx" | "pdf">("ofx");
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const fetchImports = async () => {
      try {
        const response = await api.listImports({ token });
        setImports(response.items);
      } catch {
        router.push("/login");
      } finally {
        setLoading(false);
      }
    };

    void fetchImports();
    const interval = setInterval(() => {
      void fetchImports();
    }, 4000);

    return () => clearInterval(interval);
  }, [router]);

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const form = new FormData(event.currentTarget);
    const file = form.get("statement") as File | null;
    const bankName = String(form.get("bank_name") ?? "").trim();
    const accountMasked = String(form.get("account_masked") ?? "").trim();

    if (!file || file.size === 0) {
      setToasts([{ id: toastId, message: "Selecione um arquivo OFX ou CSV" }]);
      return;
    }

    setSending(true);
    try {
      const detectedMethod = detectMethod(file.name);
      const importMethod = method === "pdf" ? "pdf" : detectedMethod;
      const hash = await fileHash(file);
      const presign = await api.presignImport({ filename: file.name, content_type: file.type || "application/octet-stream" }, { token });

      const putResponse = await fetch(presign.url, {
        method: "PUT",
        headers: {
          "Content-Type": file.type || "application/octet-stream",
          "x-amz-server-side-encryption": "AES256",
        },
        body: file,
      });
      if (!putResponse.ok) {
        throw new Error("Upload para S3 falhou");
      }

      await api.createImport(
        {
          s3_key: presign.key,
          file_hash: hash,
          bank_name: bankName || undefined,
          account_masked: accountMasked || undefined,
          method: importMethod,
        },
        { token },
      );

      const updated = await api.listImports({ token });
      setImports(updated.items);
      setToasts([{ id: toastId, message: importMethod === "pdf" ? "PDF enviado. Se o extrato exigir OCR, o status mostrará instruções de validação." : "Arquivo enviado e importação em processamento" }]);
      (event.currentTarget as HTMLFormElement).reset();
    } catch (error) {
      setToasts([{ id: toastId, message: `Erro na importação: ${String(error)}` }]);
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Importar Extratos"
        subtitle="Envie OFX, CSV ou PDF e acompanhe o processamento em tempo real"
        actions={<Button variant="ghost" onClick={() => router.push("/inbox")}>Ver lançamentos no Inbox</Button>}
      />

      <Surface title="Novo upload" actions={<Chip tone="info">Drag & drop pronto</Chip>}>
        <form className="form-grid" onSubmit={handleUpload}>
          <div className="premium-grid-2">
            <select className="fin-select" value={method} onChange={(event) => setMethod(event.target.value as "csv" | "ofx" | "pdf") }>
              <option value="ofx">OFX</option>
              <option value="csv">CSV</option>
              <option value="pdf">PDF</option>
            </select>
            <input className="fin-input" type="file" name="statement" accept=".ofx,.csv,.pdf,text/csv,application/ofx,application/pdf" required />
          </div>
          <input className="fin-input" name="bank_name" placeholder="Banco (opcional)" />
          <input className="fin-input" name="account_masked" placeholder="Conta mascarada (opcional)" />
          <Surface>
            <small className="muted-text">Requisitos: arquivo único, sem senha e com datas/valores legíveis. Para PDF, se o processamento falhar, valide se o documento contém texto selecionável (OCR pode ser necessário).</small>
          </Surface>
          <Button type="submit" disabled={sending} loading={sending}>{method === "pdf" ? "Importar PDF" : "Enviar e processar"}</Button>
        </form>
      </Surface>

      <Surface title="Status das importações">
        {loading ? (
          <div style={{ display: "grid", gap: "0.6rem" }}>
            <Skeleton height={76} />
            <Skeleton height={76} />
          </div>
        ) : imports.length === 0 ? (
          <EmptyState title="Sem importações" description="Faça upload do primeiro extrato para iniciar o processamento." />
        ) : (
          <div style={{ display: "grid", gap: "0.7rem" }}>
            {imports.map((item) => (
              <Card key={item.id} title={`${item.method.toUpperCase()} • ${item.bank_name ?? "Banco não informado"}`}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <Chip tone={item.status === "DONE" ? "entry" : item.status === "FAILED" ? "exit" : "pending"}>{item.status}</Chip>
                  <small>{new Date(item.created_at).toLocaleString("pt-BR")}</small>
                </div>
                <p style={{ marginBottom: 6 }}><strong>Arquivo:</strong> {item.s3_key}</p>
                <p style={{ marginBottom: 6 }}><strong>Conta:</strong> {item.account_masked ?? "n/d"}</p>
                <p style={{ marginBottom: 0 }}><strong>Logs:</strong> {(item.logs ?? []).join(" • ") || "Sem logs"}</p>
                {item.method.toLowerCase() === "pdf" ? <small className="muted-text">PDF pode exigir OCR dependendo do banco.</small> : null}
                {item.error_message ? (
                  <p style={{ color: "#fca5a5" }}>
                    <strong>Erro:</strong> O processamento falhou. Consulte os logs para orientação e tente reenviar o arquivo.
                  </p>
                ) : null}
              </Card>
            ))}
          </div>
        )}
      </Surface>
      <ToastHost items={toasts} />
    </>
  );
}
