"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";
import type { CategoryItem, RuleItem } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

export default function RulesPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [rules, setRules] = useState<RuleItem[]>([]);
  const [categoryName, setCategoryName] = useState("");
  const [categoryType, setCategoryType] = useState<"in" | "out" | "both">("both");
  const [ruleText, setRuleText] = useState("");
  const [ruleBank, setRuleBank] = useState("");
  const [ruleType, setRuleType] = useState<"all" | "in" | "out">("all");
  const [ruleMin, setRuleMin] = useState("");
  const [ruleMax, setRuleMax] = useState("");
  const [ruleLogic, setRuleLogic] = useState<"and" | "or">("and");
  const [rulePriority, setRulePriority] = useState("10");
  const [ruleCategoryId, setRuleCategoryId] = useState("");
  const [previewCount, setPreviewCount] = useState<number | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function loadAll() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const [categoriesResponse, rulesResponse] = await Promise.all([
      api.listCategories({ token }),
      api.listRules({ token }),
    ]);
    setCategories(categoriesResponse.items);
    setRules(rulesResponse.items);
  }

  useEffect(() => {
    void loadAll()
      .catch(() => router.push("/login"))
      .finally(() => setLoading(false));
  }, [router]);

  function buildConditions(): Record<string, unknown> {
    const conditions: Array<Record<string, unknown>> = [];
    if (ruleText.trim()) conditions.push({ type: "text_contains", value: ruleText.trim() });
    if (ruleBank.trim()) conditions.push({ type: "bank_or_account", value: ruleBank.trim() });
    if (ruleType !== "all") conditions.push({ type: "tx_type", value: ruleType });
    if (ruleMin.trim() || ruleMax.trim()) {
      conditions.push({
        type: "amount_range",
        min: ruleMin.trim() ? Number(ruleMin) : undefined,
        max: ruleMax.trim() ? Number(ruleMax) : undefined,
      });
    }

    if (conditions.length === 1) return conditions[0] as Record<string, unknown>;
    return { type: ruleLogic, conditions };
  }

  async function handleCreateCategory() {
    const token = getToken();
    if (!token || !categoryName.trim()) return;
    try {
      await api.createCategory({ name: categoryName.trim(), type: categoryType }, { token });
      setCategoryName("");
      await loadAll();
      setToasts([{ id: toastId, message: "Categoria criada" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao criar categoria: ${String(error)}` }]);
    }
  }

  async function handleDeleteCategory(id: string) {
    const token = getToken();
    if (!token) return;
    if (!window.confirm("Excluir categoria?")) return;
    try {
      await api.deleteCategory(id, { token });
      await loadAll();
      setToasts([{ id: toastId, message: "Categoria removida" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao remover categoria: ${String(error)}` }]);
    }
  }

  async function handlePreviewRule() {
    const token = getToken();
    if (!token) return;
    try {
      const response = await api.testRule({ conditions_json: buildConditions() }, { token });
      setPreviewCount(response.affected_count);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha no teste da regra: ${String(error)}` }]);
    }
  }

  async function handleCreateRule() {
    const token = getToken();
    if (!token || !ruleCategoryId) {
      setToasts([{ id: toastId, message: "Selecione a categoria da regra" }]);
      return;
    }
    try {
      await api.createRule(
        {
          priority: Number(rulePriority || "10"),
          enabled: true,
          conditions_json: buildConditions(),
          action_json: { set_category_id: ruleCategoryId },
        },
        { token },
      );
      setRuleText("");
      setRuleBank("");
      setRuleMin("");
      setRuleMax("");
      setPreviewCount(null);
      await loadAll();
      setToasts([{ id: toastId, message: "Regra criada" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao criar regra: ${String(error)}` }]);
    }
  }

  async function handleToggleRule(rule: RuleItem) {
    const token = getToken();
    if (!token) return;
    try {
      await api.updateRule(rule.id, { enabled: !rule.enabled }, { token });
      await loadAll();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao alterar regra: ${String(error)}` }]);
    }
  }

  async function handleDeleteRule(rule: RuleItem) {
    const token = getToken();
    if (!token) return;
    if (!window.confirm("Excluir regra?")) return;
    try {
      await api.deleteRule(rule.id, { token });
      await loadAll();
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao excluir regra: ${String(error)}` }]);
    }
  }

  async function handleTestSavedRule(rule: RuleItem) {
    const token = getToken();
    if (!token) return;
    try {
      const response = await api.testSavedRule(rule.id, { token });
      setToasts([{ id: toastId, message: `Regra afetaria ${response.affected_count} pendente(s)` }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha no teste: ${String(error)}` }]);
    }
  }

  async function handleApplyPending() {
    const token = getToken();
    if (!token) return;
    try {
      const response = await api.applyPendingRules({ token });
      setToasts([{ id: toastId, message: `Classificados ${response.classified} de ${response.checked}` }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao aplicar pendentes: ${String(error)}` }]);
    }
  }

  return (
    <>
      <PageHeader
        title="Regras & Categorias"
        subtitle="Automatize classificação com prioridade, teste e aplicação em lote"
        actions={<Button variant="warning" onClick={handleApplyPending}>Aplicar aos pendentes</Button>}
      />

      <Card title="Categorias">
        <div className="row" style={{ marginBottom: 10 }}>
          <input className="fin-input" placeholder="Nome da categoria" value={categoryName} onChange={(event) => setCategoryName(event.target.value)} />
          <select className="fin-select" value={categoryType} onChange={(event) => setCategoryType(event.target.value as "in" | "out" | "both") }>
            <option value="both">Ambas</option>
            <option value="in">Entrada</option>
            <option value="out">Saída</option>
          </select>
          <Button onClick={handleCreateCategory}>Criar categoria</Button>
        </div>

        {loading ? (
          <Skeleton height={24} />
        ) : categories.length === 0 ? (
          <EmptyState title="Sem categorias" description="Crie categorias para classificar os lançamentos." />
        ) : (
          <div style={{ display: "grid", gap: "0.7rem" }}>
            {categories.map((category) => (
              <Card key={category.id} title={category.name}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <Chip tone="info">{category.type}</Chip>
                  <Button variant="danger" onClick={() => void handleDeleteCategory(category.id)}>Excluir</Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </Card>

      <Card title="Nova regra">
        <div className="form-grid">
          <small>Prioridade menor número aplica primeiro. Conflitos: vence a primeira regra que bater.</small>
          <input className="fin-input" placeholder="Contém texto" value={ruleText} onChange={(event) => setRuleText(event.target.value)} />
          <input className="fin-input" placeholder="Conta/Banco específico" value={ruleBank} onChange={(event) => setRuleBank(event.target.value)} />
          <select className="fin-select" value={ruleType} onChange={(event) => setRuleType(event.target.value as "all" | "in" | "out") }>
            <option value="all">Tipo: qualquer</option>
            <option value="in">Somente entrada</option>
            <option value="out">Somente saída</option>
          </select>
          <div className="row">
            <input className="fin-input" placeholder="Valor mínimo" value={ruleMin} onChange={(event) => setRuleMin(event.target.value)} />
            <input className="fin-input" placeholder="Valor máximo" value={ruleMax} onChange={(event) => setRuleMax(event.target.value)} />
          </div>
          <select className="fin-select" value={ruleLogic} onChange={(event) => setRuleLogic(event.target.value as "and" | "or") }>
            <option value="and">Combinação AND</option>
            <option value="or">Combinação OR</option>
          </select>
          <input className="fin-input" placeholder="Prioridade" value={rulePriority} onChange={(event) => setRulePriority(event.target.value)} />
          <select className="fin-select" value={ruleCategoryId} onChange={(event) => setRuleCategoryId(event.target.value)}>
            <option value="">Categoria da ação</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </select>

          <div className="row" style={{ justifyContent: "space-between" }}>
            <Button variant="ghost" onClick={handlePreviewRule}>Testar regra</Button>
            {previewCount !== null ? <small>Afeta {previewCount} raw pendente(s)</small> : null}
          </div>

          <Button onClick={handleCreateRule}>Salvar regra</Button>
        </div>
      </Card>

      <Card title="Regras cadastradas">
        {loading ? (
          <Skeleton height={24} />
        ) : rules.length === 0 ? (
          <EmptyState title="Sem regras" description="Crie a primeira regra para aprender classificações." />
        ) : (
          <div style={{ display: "grid", gap: "0.7rem" }}>
            {rules.map((rule) => (
              <Card key={rule.id} title={`Prioridade ${rule.priority}`}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <Chip tone={rule.enabled ? "entry" : "pending"}>{rule.enabled ? "ATIVA" : "INATIVA"}</Chip>
                  <small>{new Date(rule.updated_at).toLocaleString("pt-BR")}</small>
                </div>
                <p style={{ marginBottom: 6 }}><strong>Condições:</strong> {JSON.stringify(rule.conditions_json)}</p>
                <p style={{ marginBottom: 6 }}><strong>Ação:</strong> {JSON.stringify(rule.action_json)}</p>
                <div className="row">
                  <Button variant="ghost" onClick={() => void handleTestSavedRule(rule)}>Testar regra</Button>
                  <Button variant="warning" onClick={() => void handleToggleRule(rule)}>{rule.enabled ? "Desativar" : "Ativar"}</Button>
                  <Button variant="danger" onClick={() => void handleDeleteRule(rule)}>Excluir</Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </Card>

      <ToastHost items={toasts} />
    </>
  );
}
