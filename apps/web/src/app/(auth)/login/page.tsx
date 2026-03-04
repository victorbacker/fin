"use client";

import { FormEvent, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, ToastHost, type ToastItem } from "@fin/ui";
import { api } from "../../../components/api";
import { saveToken } from "../../../components/session";

export default function LoginPage() {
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
      saveToken(response.access_token);
      setToasts([{ id: toastId, message: "Login realizado" }]);
      router.push("/dashboard");
    } catch (error) {
      setToasts([{ id: toastId, message: `Erro no login: ${String(error)}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <Card title="Entrar">
        <form className="form-grid" onSubmit={handleSubmit}>
          <input className="fin-input" name="email" placeholder="Email" type="email" required />
          <input className="fin-input" name="password" placeholder="Senha" type="password" required minLength={8} />
          <Button type="submit" disabled={loading}>{loading ? "Processando..." : "Entrar"}</Button>
        </form>
      </Card>
      <ToastHost items={toasts} />
    </main>
  );
}
