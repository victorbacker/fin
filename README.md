# Fin SaaS — Plataforma PF + MEI/PRO

Monorepo com `apps/web`, `apps/admin`, `apps/api`, `apps/worker`, `packages/contracts` e `packages/ui`.

## Arquitetura

- `apps/web`: cliente Next.js com auth, dashboard, imports, inbox, regras, livro, gráficos, pagamentos e assinatura.
- `apps/admin`: backoffice Next.js com overview, usuários, suporte, auditoria, imports e billing.
- `apps/api`: FastAPI + Postgres + Alembic + Auth JWT + RBAC + auditoria + rate limiting.
- `apps/worker`: worker Python para consumo SQS, leitura S3 e parsing OFX/CSV com processamento assíncrono.
- `packages/contracts`: OpenAPI + tipos TypeScript + client HTTP tipado.
- `packages/ui`: design system reutilizável (Card, Button, Chip, Modal, Toast, Skeleton, EmptyState, DataTable, FilterBar).

## Segurança adotada

- Senhas com **Argon2id** (`argon2-cffi`) e hash no Postgres.
- Sessão via **JWT Bearer** com expiração curta e `jti` persistido em `sessions`.
- Multi-tenant desde o início: `tenant_id` em tabelas de domínio e consultas protegidas por contexto do usuário.
- RBAC admin: `SUPER_ADMIN`, `BILLING`, `SUPPORT`, `OPS`.
- Auditoria via middleware: ações críticas registradas em `audit_logs`.
- Proteção operacional: checagem de usuário suspenso, acessos sensíveis temporários e rate-limit para rotas críticas.

## Pré-requisitos

- Node.js 22+
- pnpm 10+
- Python 3.11+
- Docker + Docker Compose

## Variáveis de ambiente

1. Copie o arquivo raiz:

```bash
cp .env.example .env
```

2. Copie os exemplos por app:

```bash
cp apps/web/.env.example apps/web/.env
cp apps/admin/.env.example apps/admin/.env
cp apps/api/.env.example apps/api/.env
cp apps/worker/.env.example apps/worker/.env
```

## Subir infraestrutura local

```bash
docker compose up -d
```

## Provisionar S3/SQS no LocalStack (desenvolvimento)

```bash
docker exec -it fin-localstack awslocal s3 mb s3://fin-imports
docker exec -it fin-localstack awslocal sqs create-queue --queue-name fin-imports
```

Atualize seu `.env`:

```dotenv
AWS_ENDPOINT_URL=http://localhost:4566
S3_BUCKET=fin-imports
SQS_QUEUE_URL=http://localhost:4566/000000000000/fin-imports
```

## Instalar dependências

```bash
pnpm install
python -m pip install --upgrade pip
pip install -e "apps/api[dev]"
pip install -e "apps/worker[dev]"
```

## Rodar migrations

```bash
cd apps/api && alembic upgrade head && cd ../..
```

## Rodar serviços

API:

```bash
cd apps/api && uvicorn app.main:app --reload --port 8000
```

Web:

```bash
pnpm --filter @fin/web dev
```

Admin:

```bash
pnpm --filter @fin/admin dev
```

Worker:

```bash
cd apps/worker && python worker/main.py
```

## Fluxos entregues

- Upload OFX/CSV/PDF via URL pré-assinada (`/imports/presign`) com criptografia server-side.
- Criação de importação assíncrona (`/imports`) com enfileiramento em SQS.
- Worker consome fila, baixa do S3, parseia OFX/CSV, normaliza e persiste em `raw_transactions`.
- Inbox cliente (`/inbox`) com filtros, edição de descrição e exclusão auditada.
- Admin (`/admin/imports`) com listagem de importações, detalhe de logs e reprocessamento idempotente.
- Deduplicação por `file_hash` + `dedup_key` por tenant.
- Regras/categorização e visão de livro/indicadores no `web`.
- Assinatura e billing (`/billing/*` + webhook) com limites por plano.
- Backoffice completo (`/admin/users`, `/admin/support`, `/admin/audit`, `/admin/billing`, `/admin/overview`).

## Rotas do cliente (apps/web)

- `/dashboard`: visão geral com KPIs, pendências e resumo de importações.
- `/imports`: importação de extratos com OFX/CSV/PDF e status de processamento.
- `/inbox`: lançamentos brutos, classificação, regra avançada e salvar em lote.
- `/rules`: regras automáticas + CRUD de categorias.
- `/ledger`: saldos contábeis por dia com filtros.
- `/graphs`: análises de entradas/saídas, evolução e categorias.
- `/statements`: extratos importados com detalhes/log e exclusão com aviso de impacto.
- `/payments`: assinatura/plano, histórico e upgrade.
- `/pro-mei`: recursos avançados com bloqueio por plano + CTA upgrade.
- `/support`: tickets e mensagens de suporte.
- `/settings`: perfil, troca de senha e preferências.

## Gates de qualidade

```bash
pnpm lint
pnpm typecheck
pnpm test
pnpm --filter @fin/web build
pnpm --filter @fin/admin build

cd apps/api && pytest -q && ruff check app tests && mypy app
cd apps/worker && pytest -q
```

## OpenAPI e contracts

- Endpoints implementados: `/health`, `/auth/*`, `/admin/*`, `/imports/*`, `/inbox/*`, `/billing/*`, `/support/*`.
- Contrato em `packages/contracts/openapi.yaml`.
- Tipos consumidos nos frontends via `@fin/contracts` sem `any` espalhado.

Gerar tipos novamente:

```bash
pnpm contracts:generate
```

## Estado atual

- Plataforma funcional ponta-a-ponta com front web, admin, API e worker.
- Operação administrativa com trilha auditável e controles de segurança.
- Pronta para iterações de hardening final e release.

## EVIDÊNCIAS (para PR)

Adicionar ao PR os comandos executados e resultados:

```text
EVIDÊNCIAS

1) Build web/admin
- comando: pnpm --filter @fin/web build
- resultado: ...
- comando: pnpm --filter @fin/admin build
- resultado: ...

2) API + migrations
- comando: cd apps/api && alembic upgrade head
- resultado: ...
- comando: cd apps/api && pytest -q
- resultado: ...

3) Worker parse
- comando: cd apps/worker && pytest -q
- resultado: ...

4) Qualidade
- comando: pnpm lint
- resultado: ...
- comando: pnpm typecheck
- resultado: ...
- comando: pnpm test
- resultado: ...

5) E2E importação
- comando: upload -> /imports/presign -> /imports -> worker -> /inbox/raw-transactions
- resultado: PROCESSING -> DONE + inbox preenchido

6) CI
- workflow: .github/workflows/ci.yml
- status: verde
```