"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Chip, EmptyState, FilterBar, Modal, Skeleton, ToastHost, type ToastItem } from "../../../components/ui-kit";
import { PageHeader } from "../../../components/ui-kit";
import type { CategoryItem, RawTransactionItem } from "@fin/contracts";
import { api } from "../../../components/api";
import { getToken } from "../../../components/session";

export default function InboxPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState<RawTransactionItem[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<"all" | "pending" | "classified">("pending");
  const [bankFilter, setBankFilter] = useState("");
  const [query, setQuery] = useState("");
  const [manualDate, setManualDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [manualDescription, setManualDescription] = useState("");
  const [manualAmount, setManualAmount] = useState("");
  const [manualType, setManualType] = useState<"in" | "out">("out");
  const [manualCategoryId, setManualCategoryId] = useState("");
  const [activeRaw, setActiveRaw] = useState<RawTransactionItem | null>(null);
  const [rulePriority, setRulePriority] = useState("10");
  const [ruleLogic, setRuleLogic] = useState<"and" | "or">("and");
  const [ruleText, setRuleText] = useState("");
  const [ruleBank, setRuleBank] = useState("");
  const [ruleType, setRuleType] = useState<"all" | "in" | "out">("all");
  const [ruleMin, setRuleMin] = useState("");
  const [ruleMax, setRuleMax] = useState("");
  const [ruleCategoryId, setRuleCategoryId] = useState("");
  const [rulePreviewCount, setRulePreviewCount] = useState<number | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastId = useMemo(() => crypto.randomUUID(), []);

  async function loadItems() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    const response = await api.listRawTransactions(
      {
        status_filter: statusFilter,
        bank_or_account: bankFilter || undefined,
        q: query || undefined,
      },
      { token },
    );
    setItems(response.items);
  }

  async function loadCategories() {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }
    const response = await api.listCategories({ token });
    setCategories(response.items);
  }

  useEffect(() => {
    void Promise.all([loadItems(), loadCategories()])
      .catch(() => router.push("/login"))
      .finally(() => setLoading(false));
  }, [router, statusFilter, bankFilter, query]);

  async function handleEdit(item: RawTransactionItem) {
    const token = getToken();
    if (!token) return;
    const value = window.prompt("Nova descrição", item.description);
    if (!value || value.trim().length < 2) return;

    try {
      await api.updateRawTransaction(item.id, { description: value.trim() }, { token });
      await loadItems();
      setToasts([{ id: toastId, message: "Descrição atualizada" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao editar: ${String(error)}` }]);
    }
  }

  async function handleDelete(item: RawTransactionItem) {
    const token = getToken();
    if (!token) return;
    if (!window.confirm("Excluir lançamento bruto?")) return;

    try {
      await api.deleteRawTransaction(item.id, { token });
      await loadItems();
      setToasts([{ id: toastId, message: "Lançamento excluído" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao excluir: ${String(error)}` }]);
    }
  }

  async function handleClassify(item: RawTransactionItem, categoryId: string) {
    const token = getToken();
    if (!token || !categoryId) return;
    try {
      await api.classifyRawTransaction(item.id, { category_id: categoryId }, { token });
      await loadItems();
      setToasts([{ id: toastId, message: "Categoria aplicada" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao classificar: ${String(error)}` }]);
    }
  }

  async function handleSaveClassified() {
    const token = getToken();
    if (!token) return;
    try {
      const response = await api.saveClassified({ token });
      await loadItems();
      setToasts([{ id: toastId, message: `${response.saved} lançamento(s) salvo(s) no livro` }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao salvar classificados: ${String(error)}` }]);
    }
  }

  async function handleApplyPending() {
    const token = getToken();
    if (!token) return;
    try {
      const response = await api.applyPendingRules({ token });
      await loadItems();
      setToasts([{ id: toastId, message: `Regras aplicadas: ${response.classified} de ${response.checked}` }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao aplicar regras: ${String(error)}` }]);
    }
  }

  async function handleCreateManual() {
    const token = getToken();
    if (!token) return;
    if (!manualDescription || !manualAmount) {
      setToasts([{ id: toastId, message: "Preencha descrição e valor do lançamento manual" }]);
      return;
    }
    try {
      await api.createManualRawTransaction(
        {
          date: new Date(`${manualDate}T00:00:00Z`).toISOString(),
          description: manualDescription,
          amount: manualAmount,
          type: manualType,
          category_id: manualCategoryId || undefined,
        },
        { token },
      );
      setManualDescription("");
      setManualAmount("");
      setManualCategoryId("");
      await loadItems();
      setToasts([{ id: toastId, message: "Lançamento manual criado e classificado" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao criar lançamento manual: ${String(error)}` }]);
    }
  }

  function openAdvancedRule(item: RawTransactionItem) {
    setActiveRaw(item);
    setRuleText(item.description);
    setRuleBank(item.account_id || item.account_masked || item.bank_name || "");
    setRuleType(item.type);
    setRuleMin("");
    setRuleMax("");
    setRulePriority("10");
    setRuleLogic("and");
    setRuleCategoryId(item.category_id || "");
    setRulePreviewCount(null);
  }

  function buildConditions(): Record<string, unknown> {
    const conditions: Array<Record<string, unknown>> = [];
    if (ruleText.trim()) {
      conditions.push({ type: "text_contains", value: ruleText.trim() });
    }
    if (ruleBank.trim()) {
      conditions.push({ type: "bank_or_account", value: ruleBank.trim() });
    }
    if (ruleType !== "all") {
      conditions.push({ type: "tx_type", value: ruleType });
    }
    if (ruleMin.trim() || ruleMax.trim()) {
      conditions.push({
        type: "amount_range",
        min: ruleMin.trim() ? Number(ruleMin) : undefined,
        max: ruleMax.trim() ? Number(ruleMax) : undefined,
      });
    }

    if (conditions.length === 1) {
      return conditions[0] as Record<string, unknown>;
    }
    return {
      type: ruleLogic,
      conditions,
    };
  }

  async function previewAdvancedRule() {
    const token = getToken();
    if (!token) return;
    try {
      const response = await api.testRule({ conditions_json: buildConditions() }, { token });
      setRulePreviewCount(response.affected_count);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha no preview da regra: ${String(error)}` }]);
    }
  }

  async function saveAdvancedRule(applyNow: boolean) {
    const token = getToken();
    if (!token || !ruleCategoryId) {
      setToasts([{ id: toastId, message: "Selecione uma categoria para a regra" }]);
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

      if (applyNow) {
        await api.applyPendingRules({ token });
      }

      setActiveRaw(null);
      await loadItems();
      setToasts([{ id: toastId, message: applyNow ? "Regra salva e aplicada" : "Regra salva" }]);
    } catch (error) {
      setToasts([{ id: toastId, message: `Falha ao salvar regra: ${String(error)}` }]);
    }
  }

  return (
    <>
      <PageHeader
        title="Lançamentos (Inbox)"
        subtitle="Classifique, salve em lote e crie regras avançadas"
        actions={<Button variant="warning" onClick={() => router.push("/imports")}>Importar novos</Button>}
      />

      <Card title="Lançamento manual">
        <div className="form-grid">
          <input className="fin-input" type="date" value={manualDate} onChange={(event) => setManualDate(event.target.value)} />
          <input className="fin-input" placeholder="Descrição" value={manualDescription} onChange={(event) => setManualDescription(event.target.value)} />
          <input className="fin-input" placeholder="Valor" value={manualAmount} onChange={(event) => setManualAmount(event.target.value)} />
          <select className="fin-select" value={manualType} onChange={(event) => setManualType(event.target.value as "in" | "out") }>
            <option value="in">Entrada</option>
            <option value="out">Saída</option>
          </select>
          <select className="fin-select" value={manualCategoryId} onChange={(event) => setManualCategoryId(event.target.value)}>
            <option value="">Categoria (opcional)</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </select>
          <Button onClick={handleCreateManual}>Criar manual</Button>
        </div>
      </Card>

      <FilterBar>
        <select className="fin-select" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as "all" | "pending" | "classified")}>
          <option value="all">Todos</option>
          <option value="pending">Pendentes</option>
          <option value="classified">Classificados</option>
        </select>
        <input className="fin-input" placeholder="Conta/Banco" value={bankFilter} onChange={(event) => setBankFilter(event.target.value)} />
        <input className="fin-input" placeholder="Buscar descrição" value={query} onChange={(event) => setQuery(event.target.value)} />
        <Button variant="ghost" onClick={handleApplyPending}>Aplicar aos pendentes</Button>
        <Button variant="warning" onClick={handleSaveClassified}>Salvar classificados</Button>
      </FilterBar>

      <Card title="Itens">
        {loading ? (
          <Skeleton height={24} />
        ) : items.length === 0 ? (
          <EmptyState title="Inbox vazio" description="Sem lançamentos para os filtros selecionados." />
        ) : (
          <div style={{ display: "grid", gap: "0.7rem" }}>
            {items.map((item) => (
              <Card key={item.id} title={new Date(item.date).toLocaleDateString("pt-BR")}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div>
                    <p style={{ margin: "0 0 6px" }}><strong>{item.description}</strong></p>
                    <small>{item.bank_name ?? "Banco n/d"} • {item.account_masked ?? "Conta n/d"}</small>
                    <div className="row" style={{ marginTop: 6 }}>
                      <small>Categoria:</small>
                      <select
                        className="fin-select"
                        value={item.category_id || ""}
                        onChange={(event) => void handleClassify(item, event.target.value)}
                      >
                        <option value="">Selecionar</option>
                        {categories.map((category) => (
                          <option key={category.id} value={category.id}>{category.name}</option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <div style={{ textAlign: "right" }}>
                    <Chip tone={item.type === "in" ? "entry" : "exit"}>{item.type === "in" ? "Entrada" : "Saída"}</Chip>
                    <p style={{ margin: "6px 0 0", color: item.type === "in" ? "#86efac" : "#fca5a5" }}>
                      R$ {Number(item.amount).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}
                    </p>
                  </div>
                </div>
                <div className="row" style={{ justifyContent: "space-between", marginTop: 8 }}>
                  <Chip tone={item.status === "CLASSIFIED" ? "info" : "pending"}>{item.status}</Chip>
                  <div className="row">
                    <Button variant="ghost" onClick={() => handleEdit(item)}>Editar descrição</Button>
                    <Button variant="warning" onClick={() => openAdvancedRule(item)}>Regra Avançada</Button>
                    <Button variant="danger" onClick={() => handleDelete(item)}>Excluir</Button>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </Card>

      <Modal open={activeRaw !== null} title="Regra Avançada" onClose={() => setActiveRaw(null)}>
        <div className="form-grid">
          <small>Usando lançamento como exemplo: {activeRaw?.description}</small>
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
          <input className="fin-input" placeholder="Prioridade (menor número aplica primeiro)" value={rulePriority} onChange={(event) => setRulePriority(event.target.value)} />
          <select className="fin-select" value={ruleCategoryId} onChange={(event) => setRuleCategoryId(event.target.value)}>
            <option value="">Selecione a categoria da ação</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </select>

          <div className="row" style={{ justifyContent: "space-between" }}>
            <Button variant="ghost" onClick={previewAdvancedRule}>Preview de impacto</Button>
            {rulePreviewCount !== null ? <small>Afetaria {rulePreviewCount} raw pendente(s)</small> : null}
          </div>

          <div className="row">
            <Button variant="warning" onClick={() => void saveAdvancedRule(false)}>Salvar regra</Button>
            <Button onClick={() => void saveAdvancedRule(true)}>Salvar e aplicar agora</Button>
          </div>
        </div>
      </Modal>
      <ToastHost items={toasts} />
    </>
  );
}
