"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";
import { Button, EmptyState, Skeleton } from "../../../components/ui-kit";
import { PageHeader, StatCard, Surface, TransactionCard } from "../../../components/ui-kit";
import type { AnalyticsResponse, RawTransactionItem, StatementImportSummary } from "@fin/contracts";

const money = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export default function DashboardPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState("");
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [pending, setPending] = useState<RawTransactionItem[]>([]);
  const [imports, setImports] = useState<StatementImportSummary[]>([]);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    Promise.all([
      api.me({ token }),
      api.listAnalytics({ top_limit: 5 }, { token }),
      api.listRawTransactions({ status_filter: "pending" }, { token }),
      api.listImports({ token }),
    ])
      .then(([me, analyticsResponse, pendingResponse, importsResponse]) => {
        setName(me.user.full_name);
        setAnalytics(analyticsResponse);
        setPending(pendingResponse.items.slice(0, 3));
        setImports(importsResponse.items.slice(0, 4));
      })
      .catch(() => {
        router.push("/login");
      })
      .finally(() => {
        setLoading(false);
      });
  }, [router]);

  const monthlyIn = Number(analytics?.monthly.total_in ?? "0");
  const monthlyOut = Number(analytics?.monthly.total_out ?? "0");
  const estimated = monthlyIn - monthlyOut;
  const chartTotal = Math.max(monthlyIn, monthlyOut, 1);

  return (
    <>
      <PageHeader
        title="Visão Geral"
        subtitle={loading ? "Carregando dados" : `Bem-vindo, ${name}`}
        actions={<Button variant="warning" onClick={() => router.push("/imports")}>Importar extrato</Button>}
      />

      {loading ? (
        <div className="premium-grid-4">
          <Skeleton height={112} />
          <Skeleton height={112} />
          <Skeleton height={112} />
          <Skeleton height={112} />
        </div>
      ) : (
        <div className="premium-grid-4">
          <StatCard title="Saldo estimado" value={money.format(estimated)} hint="Período atual" tone="info" />
          <StatCard title="Entradas" value={money.format(monthlyIn)} hint="Mês atual" tone="entry" />
          <StatCard title="Saídas" value={money.format(monthlyOut)} hint="Mês atual" tone="exit" />
          <StatCard title="Pendentes" value={String(pending.length)} hint="Para classificar" tone="pending" />
        </div>
      )}

      <div className="premium-grid-2" style={{ marginTop: "0.8rem" }}>
        <Surface title="Entradas x Saídas">
          <div style={{ display: "grid", gap: "0.55rem" }}>
            <div>
              <small>Entradas</small>
              <div style={{ height: 10, borderRadius: 999, background: "#dcfce7" }}>
                <div style={{ width: `${(monthlyIn / chartTotal) * 100}%`, height: 10, borderRadius: 999, background: "#16a34a" }} />
              </div>
            </div>
            <div>
              <small>Saídas</small>
              <div style={{ height: 10, borderRadius: 999, background: "#fee2e2" }}>
                <div style={{ width: `${(monthlyOut / chartTotal) * 100}%`, height: 10, borderRadius: 999, background: "#dc2626" }} />
              </div>
            </div>
          </div>
        </Surface>

        <Surface title="Pendências" actions={<Button onClick={() => router.push("/inbox")}>Classificar agora</Button>}>
          {pending.length === 0 ? (
            <EmptyState title="Sem pendências" description="Tudo classificado por aqui. Continue importando para manter atualizado." />
          ) : (
            <div style={{ display: "grid", gap: "0.6rem" }}>
              {pending.map((item) => (
                <TransactionCard
                  key={item.id}
                  title={item.description}
                  subtitle={new Date(item.date).toLocaleDateString("pt-BR")}
                  amount={money.format(Number(item.amount))}
                  tone={item.type === "in" ? "entry" : "exit"}
                />
              ))}
            </div>
          )}
        </Surface>
      </div>

      <Surface title="Importações recentes" actions={<Button variant="ghost" onClick={() => router.push("/statements")}>Ver todas</Button>}>
        {imports.length === 0 ? (
          <EmptyState title="Sem importações" description="Comece importando seu primeiro extrato em OFX, CSV ou PDF." />
        ) : (
          <div style={{ display: "grid", gap: "0.55rem" }}>
            {imports.map((item) => (
              <Surface key={item.id}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <strong>{item.bank_name ?? "Banco não informado"}</strong>
                  <small>{item.status}</small>
                </div>
                <small className="muted-text">{item.method.toUpperCase()} • {new Date(item.created_at).toLocaleString("pt-BR")}</small>
              </Surface>
            ))}
          </div>
        )}
      </Surface>
    </>
  );
}
