"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";
import { Button, Card, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";

type Tab = "profile" | "security" | "prefs";

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>("profile");
  const [loading, setLoading] = useState(true);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [currency, setCurrency] = useState("BRL");
  const [dateFormat, setDateFormat] = useState("dd/MM/yyyy");
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  useEffect(() => {
    const token = getToken();
    if (!token) return;

    api
      .me({ token })
      .then((response) => {
        setFullName(response.user.full_name);
        setEmail(response.user.email);
      })
      .catch((error) => {
        setToasts([{ id: toastId, message: `Erro ao carregar perfil: ${String(error)}` }]);
      })
      .finally(() => setLoading(false));
  }, []);

  async function handleSaveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = getToken();
    if (!token) return;

    try {
      const response = await api.updateProfile({ full_name: fullName, email }, { token });
      setFullName(response.user.full_name);
      setEmail(response.user.email);
      setToasts([{ id: toastId, message: "Perfil atualizado" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao salvar perfil: ${String(error)}` }]);
    }
  }

  async function handleChangePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = getToken();
    if (!token) return;

    const form = new FormData(event.currentTarget);
    const currentPassword = String(form.get("current_password") ?? "");
    const newPassword = String(form.get("new_password") ?? "");
    const confirmPassword = String(form.get("confirm_password") ?? "");

    if (newPassword !== confirmPassword) {
      setToasts([{ id: toastId, message: "A confirmação de senha não confere" }]);
      return;
    }

    try {
      await api.changePassword({ current_password: currentPassword, new_password: newPassword }, { token });
      setToasts([{ id: toastId, message: "Senha alterada com sucesso" }]);
      (event.currentTarget as HTMLFormElement).reset();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao trocar senha: ${String(error)}` }]);
    }
  }

  return (
    <>
      <PageHeader title="Configurações" subtitle="Perfil, segurança e preferências da conta" />

      <div className="row" style={{ marginBottom: "0.8rem" }}>
        <Button variant={tab === "profile" ? "warning" : "ghost"} onClick={() => setTab("profile")}>Perfil</Button>
        <Button variant={tab === "security" ? "warning" : "ghost"} onClick={() => setTab("security")}>Segurança</Button>
        <Button variant={tab === "prefs" ? "warning" : "ghost"} onClick={() => setTab("prefs")}>Preferências</Button>
      </div>

      {loading ? (
        <Card title="Carregando">
          <p>Obtendo dados do usuário...</p>
        </Card>
      ) : tab === "profile" ? (
        <Card title="Dados do perfil">
          <form className="form-grid" onSubmit={handleSaveProfile}>
            <label>
              Nome
              <input className="fin-input" value={fullName} onChange={(event) => setFullName(event.target.value)} minLength={2} required />
            </label>
            <label>
              Email
              <input className="fin-input" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
            </label>
            <Button type="submit">Salvar perfil</Button>
          </form>
        </Card>
      ) : tab === "security" ? (
        <Card title="Trocar senha">
          <form className="form-grid" onSubmit={handleChangePassword}>
            <input className="fin-input" name="current_password" type="password" placeholder="Senha atual" minLength={8} required />
            <input className="fin-input" name="new_password" type="password" placeholder="Nova senha" minLength={8} required />
            <input className="fin-input" name="confirm_password" type="password" placeholder="Confirmar nova senha" minLength={8} required />
            <Button type="submit">Atualizar senha</Button>
          </form>
          <p className="muted-text" style={{ marginTop: "0.8rem" }}>Dica de segurança: use uma senha forte com letras, números e caracteres especiais.</p>
        </Card>
      ) : (
        <Card title="Preferências">
          <div className="form-grid">
            <label>
              Moeda
              <select className="fin-select" value={currency} onChange={(event) => setCurrency(event.target.value)}>
                <option value="BRL">BRL (R$)</option>
                <option value="USD">USD ($)</option>
                <option value="EUR">EUR (€)</option>
              </select>
            </label>
            <label>
              Formato de data
              <select className="fin-select" value={dateFormat} onChange={(event) => setDateFormat(event.target.value)}>
                <option value="dd/MM/yyyy">dd/MM/yyyy</option>
                <option value="yyyy-MM-dd">yyyy-MM-dd</option>
                <option value="MM/dd/yyyy">MM/dd/yyyy</option>
              </select>
            </label>
            <Button onClick={() => setToasts([{ id: toastId, message: "Preferências salvas localmente" }])}>Salvar preferências</Button>
          </div>
        </Card>
      )}

      <ToastHost items={toasts} />
    </>
  );
}
