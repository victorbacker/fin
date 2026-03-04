"use client";

import type { PropsWithChildren, ReactNode } from "react";
import { Button, Card, Chip, EmptyState, FilterBar, Modal, Skeleton, ToastHost, type ToastItem } from "@fin/ui";

export { Button, Card, Chip, EmptyState, FilterBar, Modal, Skeleton, ToastHost };
export type { ToastItem };

export function PageHeader(props: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <header className="page-header">
      <div>
        <h1>{props.title}</h1>
        {props.subtitle ? <p>{props.subtitle}</p> : null}
      </div>
      {props.actions ? <div className="row">{props.actions}</div> : null}
    </header>
  );
}

export function StatCard(props: { title: string; value: ReactNode; hint?: string; tone?: "entry" | "exit" | "pending" | "info" }) {
  return (
    <Card>
      <div className="stat-card">
        <small>{props.title}</small>
        <strong>{props.value}</strong>
        {props.hint ? <span className="muted-text">{props.hint}</span> : null}
        {props.tone ? <Chip tone={props.tone}>{props.tone === "entry" ? "Entrada" : props.tone === "exit" ? "Saída" : props.tone === "pending" ? "Pendente" : "Info"}</Chip> : null}
      </div>
    </Card>
  );
}

export function Surface(props: PropsWithChildren<{ title?: string; actions?: ReactNode }>) {
  return (
    <Card>
      {(props.title || props.actions) ? (
        <div className="surface-header">
          {props.title ? <h3>{props.title}</h3> : <span />}
          {props.actions}
        </div>
      ) : null}
      {props.children}
    </Card>
  );
}

export function TransactionCard(props: PropsWithChildren<{ title: string; amount: string; tone: "entry" | "exit"; subtitle?: string; footer?: ReactNode }>) {
  return (
    <Card>
      <div className="tx-card-head">
        <div>
          <strong>{props.title}</strong>
          {props.subtitle ? <p>{props.subtitle}</p> : null}
        </div>
        <div className="tx-card-value">
          <Chip tone={props.tone}>{props.tone === "entry" ? "Entrada" : "Saída"}</Chip>
          <strong className={props.tone === "entry" ? "money-entry" : "money-exit"}>{props.amount}</strong>
        </div>
      </div>
      {props.children}
      {props.footer ? <div className="tx-card-footer">{props.footer}</div> : null}
    </Card>
  );
}
