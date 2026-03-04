"use client";

import { FormEvent, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, ToastHost, type ToastItem } from "@fin/ui";
import { api } from "../../../components/api";
import { saveToken } from "../../../components/session";

const ADMIN_ROLES = ["SUPER_ADMIN", "BILLING", "SUPPORT", "OPS"];

export default function AdminLoginPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setLoading(true);

    try {
      const response = await api.login({
        email: String(form.get("email") ?? ""),
        password: String(form.get("password") ?? ""),
      });

      if (!ADMIN_ROLES.includes(response.user.role)) {
        throw new Error("Usuário sem role administrativa");
      }

      saveToken(response.access_token);
      setToasts([{ id: toastId, message: "Login admin realizado" }]);
      router.push("/overview");
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha no login admin: ${String(error)}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <Card title="Admin Login">
        <form className="form-grid" onSubmit={handleSubmit}>
          <input className="fin-input" name="email" type="email" placeholder="Email admin" required />
          <input className="fin-input" name="password" type="password" placeholder="Senha" required minLength={8} />
          <Button type="submit" disabled={loading}>{loading ? "Processando..." : "Entrar"}</Button>
        </form>
      </Card>
      <ToastHost items={toasts} />
    </main>
  );
}
