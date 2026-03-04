"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { api } from "./api";
import { clearToken, getToken } from "./session";
import { Button, Skeleton } from "@fin/ui";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Visão Geral" },
  { href: "/imports", label: "Importar Extratos" },
  { href: "/inbox", label: "Lançamentos" },
  { href: "/rules", label: "Regras & Categorias" },
  { href: "/ledger", label: "Saldos Contábeis" },
  { href: "/graphs", label: "Gráficos" },
  { href: "/statements", label: "Extratos Importados" },
  { href: "/payments", label: "Pagamentos / Plano" },
  { href: "/pro-mei", label: "Pro/MEI" },
  { href: "/support", label: "Suporte" },
  { href: "/settings", label: "Configurações" },
];

export function ClientShell(props: { children: ReactNode; userName?: string; userEmail?: string; loadingUser?: boolean }) {
  const pathname = usePathname();
  const router = useRouter();
  const [collapsed, setCollapsed] = useState(false);
  const [period, setPeriod] = useState("30d");
  const [account, setAccount] = useState("all");
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function handleLogout() {
    const token = getToken();
    if (token) {
      try {
        await api.logout({ token });
      } catch {
        // noop
      }
    }
    clearToken();
    router.push(`/login?m=${toastId}`);
  }

  return (
    <div className={`client-shell ${collapsed ? "collapsed" : ""}`}>
      <aside className="client-sidebar">
        <div className="sidebar-top">
          <strong>Fin</strong>
          <Button variant="ghost" onClick={() => setCollapsed((prev) => !prev)}>{collapsed ? ">" : "<"}</Button>
        </div>

        <nav className="sidebar-nav" aria-label="Navegação principal">
          {NAV_ITEMS.map((item) => {
            const active = pathname.startsWith(item.href);
            return (
              <Link key={item.href} href={item.href} className={`sidebar-link ${active ? "active" : ""}`}>
                {item.label}
              </Link>
            );
          })}
        </nav>

        <footer className="sidebar-footer">
          <div className="profile-mini">
            <div className="avatar">{(props.userName ?? "U").slice(0, 1).toUpperCase()}</div>
            <div>
              {props.loadingUser ? <Skeleton height={14} /> : <strong>{props.userName || "Usuário"}</strong>}
              <small>{props.userEmail || ""}</small>
            </div>
          </div>
          <Button variant="danger" onClick={handleLogout}>Sair</Button>
        </footer>
      </aside>

      <div className="client-main-wrap">
        <header className="client-topbar">
          <div className="topbar-filters">
            <select className="fin-select" value={period} onChange={(event) => setPeriod(event.target.value)}>
              <option value="7d">Últimos 7 dias</option>
              <option value="30d">Últimos 30 dias</option>
              <option value="month">Mês atual</option>
              <option value="custom">Personalizado</option>
            </select>
            <select className="fin-select" value={account} onChange={(event) => setAccount(event.target.value)}>
              <option value="all">Todas as contas</option>
            </select>
          </div>
          <Button variant="warning" onClick={() => router.push("/imports")}>Importar</Button>
        </header>

        <main className="client-main">{props.children}</main>
      </div>
    </div>
  );
}
