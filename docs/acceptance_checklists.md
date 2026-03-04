# Acceptance Checklists — Fin SaaS

## A) Checklist por tela

## Home
- [ ] Exibe resumo financeiro real do tenant logado (sem dados mockados).
- [ ] Respeita período selecionado e timezone configurado.
- [ ] KPIs batem com dados do Livro/Extratos.
- [ ] Sem vazamento de dados entre tenants.

## Importar
- [ ] Permite upload real via presigned URL S3.
- [ ] Mostra status por arquivo (`uploaded`, `queued`, `processing`, `done`, `error`).
- [ ] Bloqueia formatos inválidos com mensagem clara.
- [ ] Registra auditoria de upload.

## Inbox
- [ ] Lista itens importados pendentes de classificação.
- [ ] Permite aplicar regra/categoria manual ou em lote.
- [ ] Exibe motivo de erro de parsing quando houver.
- [ ] Atualiza estado em tempo hábil após processamento do worker.

## Regras/Categorias
- [ ] CRUD completo de categorias e regras.
- [ ] Regras têm prioridade e escopo determinísticos.
- [ ] Conflitos são resolvidos de forma previsível.
- [ ] Alterações geram auditoria.

## Livro
- [ ] Mostra lançamentos persistidos e reconciliados.
- [ ] Totais por período fecham com extratos/importações válidas.
- [ ] Filtros por conta/categoria/período funcionam.
- [ ] Exportação (se disponível no escopo) usa dados reais do tenant.

## Extratos
- [ ] Exibe histórico de extratos/importações por conta/período.
- [ ] Permite drill-down até transação de origem.
- [ ] Indica claramente status de reconciliação.

## Gráficos
- [ ] Gráficos usam agregações reais do backend.
- [ ] Valores batem com Livro no mesmo período.
- [ ] Mudança de filtro atualiza visualizações sem inconsistências.

## Assinatura
- [ ] Mostra plano atual, status, próxima cobrança e limites.
- [ ] Inicia checkout Mercado Pago com retorno válido.
- [ ] Reflete mudanças após webhook confirmado.
- [ ] Aplica bloqueios de limite conforme plano.

## Suporte
- [ ] Abre ticket real associado ao tenant/usuário.
- [ ] Mostra histórico de interações.
- [ ] Permite anexos via S3 (quando aplicável).

## Config
- [ ] Permite atualizar perfil e preferências válidas.
- [ ] Permite gestão de membros/permissões conforme role.
- [ ] Alterações sensíveis exigem reautenticação quando definido.

---

## B) Checklist por fluxo E2E

## Fluxo: importar -> classificar -> salvar -> livro
- [ ] Usuário autenticado realiza upload com sucesso para S3.
- [ ] API registra importação e publica mensagem no SQS.
- [ ] Worker processa arquivo, normaliza e persiste transações.
- [ ] Inbox exibe itens pendentes e permite classificação.
- [ ] Regras automáticas + ação manual atualizam categoria final.
- [ ] Persistência final gera lançamentos no Livro.
- [ ] Livro reflete totais corretos do período sem divergência.

## Fluxo: assinatura -> webhook -> limites
- [ ] Usuário inicia assinatura via Mercado Pago.
- [ ] Webhook é recebido e validado com segurança.
- [ ] Evento é processado com idempotência (sem duplicação).
- [ ] Estado da assinatura é atualizado no banco.
- [ ] Limites do plano são aplicados imediatamente.
- [ ] UI de Assinatura e bloqueios de funcionalidade refletem novo estado.

## Fluxo admin: usuários -> importações -> webhooks -> suporte
- [ ] Login admin ocorre no `apps/admin` separado.
- [ ] RBAC impede acesso fora da função.
- [ ] Admin consulta usuários e suas assinaturas sem quebrar isolamento.
- [ ] Admin audita histórico de importações e falhas de parsing.
- [ ] Admin consulta/remeia processamento de webhooks com rastreabilidade.
- [ ] Admin atende ticket de suporte e registra ação em auditoria.

---

## C) Gates obrigatórios de aceite global
- [ ] CI verde em `main` (lint, typecheck, testes unit/integration/E2E).
- [ ] Zero endpoint fake, zero mock em fluxo crítico.
- [ ] Zero credencial hardcoded; tudo via env.
- [ ] `.env.example` documentado para todos os serviços.
- [ ] Senhas somente em hash forte (Argon2id) no DB.
- [ ] Multi-tenant validado por testes automatizados.
- [ ] Auditoria cobrindo ações críticas de usuário e admin.
