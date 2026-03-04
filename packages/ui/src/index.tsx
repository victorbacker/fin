import "./styles.css";
import React, { PropsWithChildren } from "react";

export type ButtonVariant = "primary" | "success" | "danger" | "warning" | "ghost";

export function Button(props: PropsWithChildren<{ variant?: ButtonVariant; type?: "button" | "submit"; onClick?: () => void; disabled?: boolean; loading?: boolean }>) {
  const { variant = "primary", type = "button", children, onClick, disabled, loading = false } = props;
  const isDisabled = disabled || loading;
  return (
    <button
      className={`fin-button ${variant}`}
      type={type}
      onClick={onClick}
      disabled={isDisabled}
      aria-busy={loading}
      aria-disabled={isDisabled}
    >
      {loading ? <span className="fin-button-spinner" aria-hidden="true" /> : null}
      <span>{children}</span>
    </button>
  );
}

export function Card(props: PropsWithChildren<{ title?: string }>) {
  return (
    <section className="fin-card">
      {props.title ? <h3 style={{ marginTop: 0 }}>{props.title}</h3> : null}
      {props.children}
    </section>
  );
}

export function Chip(props: PropsWithChildren<{ tone: "entry" | "exit" | "pending" | "info" }>) {
  return <span className={`fin-chip ${props.tone}`}>{props.children}</span>;
}

export function Skeleton(props: { height?: number }) {
  return <div className="fin-skeleton" style={{ height: props.height ?? 18 }} aria-hidden="true" />;
}

export function EmptyState(props: { title: string; description: string }) {
  return (
    <div className="fin-empty">
      <h3>{props.title}</h3>
      <p>{props.description}</p>
    </div>
  );
}

export function Modal(props: PropsWithChildren<{ open: boolean; title: string; onClose: () => void }>) {
  if (!props.open) return null;
  return (
    <div className="fin-modal-backdrop" onClick={props.onClose} role="dialog" aria-modal="true">
      <div className="fin-modal" onClick={(event) => event.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h3 style={{ margin: 0 }}>{props.title}</h3>
          <Button variant="ghost" onClick={props.onClose}>Fechar</Button>
        </div>
        <div style={{ marginTop: "0.8rem" }}>{props.children}</div>
      </div>
    </div>
  );
}

export type ToastItem = { id: string; message: string };

export function ToastHost(props: { items: ToastItem[] }) {
  return (
    <div className="fin-toast-wrap" aria-live="polite">
      {props.items.map((item) => (
        <div className="fin-toast" key={item.id}>{item.message}</div>
      ))}
    </div>
  );
}

export function DataTable<T extends Record<string, string | number>>(props: { columns: Array<{ key: keyof T; label: string }>; rows: T[] }) {
  return (
    <table className="fin-table">
      <thead>
        <tr>
          {props.columns.map((column) => (
            <th key={String(column.key)}>{column.label}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {props.rows.map((row, index) => (
          <tr key={index}>
            {props.columns.map((column) => (
              <td key={String(column.key)}>{String(row[column.key])}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function FilterBar(props: PropsWithChildren) {
  return <div className="fin-filterbar">{props.children}</div>;
}
