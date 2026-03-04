# Plano de Implementação — Fin SaaS (PF + MEI/PRO)

## 0) Princípios e decisões técnicas (congelar antes de codar)

## Stack e organização
- **Monorepo**: `pnpm` workspaces + `turbo`.
- **Frontend cliente**: Next.js (App Router) em `apps/web`.
- **Admin separado**: Next.js em `apps/admin`.
- **Backend API**: FastAPI em `apps/api`.
- **Worker assíncrono**: Python em `apps/worker` (consumidor SQS).
- **Bibliotecas compartilhadas**: `packages/contracts` (OpenAPI + tipos gerados), `packages/ui` (se necessário).

## Banco e dados
- **Postgres** como fonte de verdade.
- **Migrations versionadas** (Alembic).
- **Multi-tenant obrigatório**: `tenant_id` em todas as tabelas de domínio + RLS.
- **Senha**: `Argon2id` no DB (email/senha **não** no S3).

## Arquivos e filas
- **S3** apenas para arquivos de importação/exports/comprovantes (bucket privado).
- **Upload** via presigned URL (backend assina, frontend envia direto).
- **SQS** para pipeline de importação e processamento de webhooks/pós-processamentos.

## Pagamentos
- **Mercado Pago** para assinatura, checkout e webhooks.
- Webhook com validação de assinatura + idempotência por evento.

## Contrato API e qualidade
- **OpenAPI-first**: contrato versionado e validado em CI.
- Testes: unitários + integração + E2E (sem mocks de fluxo crítico).
- CI obrigatório verde para merge.

---

## 1) Roadmap por fases (0 → 6) em slices verticais

## Fase 0 — Fundação de engenharia
**Objetivo**: subir esqueleto real de monorepo + padrões de qualidade.

- **DB**: conectar Postgres dev/test, migrations iniciais (tenants, users, sessions, audit_logs).
- **API**: healthcheck, auth base, middleware tenant context, OpenAPI publicado.
- **UI**: bootstrap `apps/web` e `apps/admin` com login real (sem telas vazias).
- **Testes**: smoke unit + integração DB + contrato OpenAPI.
- **CI**: lint + typecheck + testes + migrations check.

**Saída da fase**: base deployável com autenticação mínima funcional e gates de qualidade.

## Fase 1 — Identidade, tenant e RBAC
**Objetivo**: acesso seguro e segregado por tenant.

- **DB**: users, memberships, roles, permissions, refresh_tokens, password_resets.
- **API**: cadastro/login/logout/refresh, RBAC policy engine, auditoria de ações críticas.
- **UI**: fluxos completos de autenticação em `web`; login + dashboard inicial em `admin`.
- **Testes**: cenários de isolamento tenant, negação de acesso por role, auditoria obrigatória.
- **CI**: testes de segurança básicos (headers, dependabot, secrets scan).

**Saída**: multi-tenant + RBAC operacional ponta-a-ponta.

## Fase 2 — Importação financeira E2E
**Objetivo**: upload e processamento real de extratos/importações.

- **DB**: tabelas de imports, import_jobs, transactions_raw, parsing_errors.
- **API**: gerar presigned URL, registrar import, publicar job no SQS, consultar status.
- **Worker**: consumir fila, baixar objeto S3, parsear, normalizar, persistir e atualizar status.
- **UI**: tela Importar + Inbox com progresso e erros reais por arquivo.
- **Testes**: E2E `upload->fila->worker->persistência->status`.
- **CI**: suíte de integração com serviços locais (Postgres + LocalStack).

**Saída**: pipeline de importação real sem dados mockados.

## Fase 3 — Regras, categorias e Livro financeiro
**Objetivo**: classificar transações e gerar visão contábil operacional.

- **DB**: categorias, regras, transactions, ledger_entries, reconciliation_status.
- **API**: CRUD de categorias/regras, motor de classificação determinístico, livro por período.
- **UI**: telas Regras/Categorias, Inbox operacional e Livro com filtros úteis.
- **Testes**: conflitos de regras, reprocessamento idempotente, cálculos por competência/caixa.
- **CI**: cobertura mínima para engine de regras e livro.

**Saída**: fluxo `importar -> classificar -> salvar -> livro` funcional.

## Fase 4 — Assinatura, planos e limites
**Objetivo**: monetização e controle de limites por plano.

- **DB**: plans, subscriptions, invoices, usage_counters, webhook_events.
- **API**: criar checkout Mercado Pago, receber webhook, aplicar/atualizar limites.
- **Worker**: processar webhook via fila com idempotência.
- **UI**: tela Assinatura com status atual, plano ativo, histórico e bloqueios por limite.
- **Testes**: E2E `assinatura->webhook->limites` + testes de duplicidade de webhook.
- **CI**: contract tests de webhook payload + regressão de limites.

**Saída**: billing real e enforcement de limites por tenant.

## Fase 5 — Admin separado + suporte + auditoria avançada
**Objetivo**: operação interna segura.

- **DB**: suporte_tickets, admin_notes, risk_flags, audit_events detalhados.
- **API**: endpoints administrativos segregados, trilha completa de alterações e acessos.
- **UI**: `apps/admin` com módulos de usuários, importações, webhooks e suporte.
- **Testes**: RBAC admin estrito, trilha de auditoria imutável, export para compliance.
- **CI**: testes E2E de fluxo admin completo.

**Saída**: `admin` pronto para operação com governança.

## Fase 6 — Hardening, observabilidade e readiness de produção
**Objetivo**: estabilidade operacional e entrega contínua.

- **DB**: índices, tuning, políticas de retenção e backup/restore testado.
- **API/Worker**: tracing, métricas, retries com DLQ, rate limiting.
- **UI**: refinamentos de UX e tratamento robusto de erros.
- **Testes**: carga básica, caos controlado em fila/webhook, testes de recuperação.
- **CI/CD**: pipelines por ambiente (dev/stg/prod), migração segura e rollback playbook.

**Saída**: plataforma pronta para produção com SLOs.

---

## 2) Lista de PRs sugeridas (com entregáveis e critérios de aceite)

## PR-01 — Monorepo + bootstrap de apps
**Entregáveis**
- Estrutura `apps/web`, `apps/admin`, `apps/api`, `apps/worker`, `packages/contracts`.
- Ferramentas (`pnpm`, `turbo`, lint, format, testes básicos).

**Aceite**
- `pnpm install && pnpm -r test` passa local e CI.
- Sem placeholder: todas rotas expostas retornam conteúdo funcional mínimo.

## PR-02 — Banco inicial + migrations + RLS base
**Entregáveis**
- Schema base tenant/user/sessions/audit.
- Alembic configurado e migrations versionadas.

**Aceite**
- Subir banco do zero via migration sem intervenção manual.
- Testes confirmam isolamento de tenant em consultas críticas.

## PR-03 — Auth completa (Argon2id) + sessão
**Entregáveis**
- Cadastro/login/logout/refresh/reset.
- Hash Argon2id, políticas de senha e lockout básico.

**Aceite**
- Nenhuma senha em texto puro no banco.
- Fluxo de autenticação E2E passando em `web`.

## PR-04 — Contrato OpenAPI + SDK/clients
**Entregáveis**
- OpenAPI versionado.
- Geração de cliente tipado consumido por `web` e `admin`.

**Aceite**
- CI falha se contrato e implementação divergirem.

## PR-05 — Upload S3 presigned + registro de import
**Entregáveis**
- Endpoint de presigned URL.
- Persistência de metadados do upload por tenant.

**Aceite**
- Arquivo sobe no S3 sem passar pelo backend como proxy de bytes.
- Chave S3 padronizada por tenant/user/import.

## PR-06 — Fila SQS + worker de parsing
**Entregáveis**
- Producer no backend, consumer no worker.
- Pipeline parse/normalização/persistência.

**Aceite**
- E2E de importação processa arquivo real e atualiza status.
- Mensagem inválida vai para DLQ.

## PR-07 — Inbox + Regras/Categorias + Livro
**Entregáveis**
- CRUD categorias e regras.
- Motor de classificação e livro operacional.

**Aceite**
- Fluxo completo `import->classificar->salvar->livro` aprovado em E2E.

## PR-08 — Mercado Pago assinatura + webhooks
**Entregáveis**
- Checkout de assinatura.
- Processamento de webhooks com idempotência.

**Aceite**
- Fluxo `assinatura->webhook->limites` testado ponta-a-ponta.
- Reenvio do mesmo webhook não duplica efeitos.

## PR-09 — App Admin com RBAC e auditoria
**Entregáveis**
- Módulos admin: usuários, importações, webhooks, suporte.
- Auditoria de ações administrativas.

**Aceite**
- Usuário sem role admin não acessa endpoints/telas admin.
- Toda ação sensível gera evento auditável.

## PR-10 — CI/CD hardening + observabilidade
**Entregáveis**
- Pipelines completos e badges.
- Métricas, logs estruturados, tracing e alertas.

**Aceite**
- CI verde obrigatório para merge.
- Checklist de release e rollback validado.

---

## 3) Decisões técnicas consolidadas

1. **Monorepo** com separação clara de apps e contratos compartilhados.
2. **Next.js** para `web` e `admin` (deploy independente).
3. **FastAPI** para API principal.
4. **Worker dedicado** para jobs assíncronos.
5. **SQS** como backbone de filas (imports/webhooks/eventos).
6. **S3 presigned URL** para upload seguro e eficiente.
7. **Postgres + migrations Alembic + RLS** para segurança multi-tenant.
8. **OpenAPI-first** como contrato canônico entre front/back.
9. **Senha com Argon2id** em DB (nunca em S3), sem credenciais hardcoded.
10. **Admin separado** em `apps/admin` com RBAC e auditoria obrigatória.

---

## 4) Pré-requisitos para iniciar execução

- Conta AWS com S3/SQS provisionados por ambiente.
- Projeto Mercado Pago com credenciais sandbox/prod.
- Estratégia de ambientes (`dev`, `stg`, `prod`) e secrets manager.
- Definição de planos comerciais PF vs MEI/PRO e respectivos limites.
