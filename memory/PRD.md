# Administrativo Donnas — PRD

## Problem statement (original, PT-BR)
> "boa tarde, vamos de projeto novo... tenho varios sites, projetos feitos. todos os projetos tem um painel adm com login e senha. eu salvo tudo em um bloco de notas kkkk muito amador, gostaria de você criar um painel para adicionar cada site, esse painel vai ser responsável por quando eu clicar em cada projeto ele vai abrir uma aba já. quero algo top, bonito diferente. login: donas senha: Seinao10@@ — não esquece de ficar consultando cada link cadastrado, se tiver online mostrar online, se tiver off mostrará offline"

## Branding final
- Nome: **Administrativo Donnas**
- Logo: `/donnas-logo.png` (verde grunge, aplicado no login, dashboard, favicon e título da aba)
- Tema: dark / terminal / command-center com acentos em emerald

## User persona
Solo developer/maker que mantém vários sites próprios (com painéis admin via login simples). Antes guardava credenciais em bloco de notas; agora tem um cofre/launcher central.

## Architecture
- **Stack**: FastAPI + MongoDB (backend), React 19 + CSS custom (frontend), Axios w/ Bearer token JWT, sonner toasts.
- **Auth**: usuário único `donas` / `Seinao10@@`, seedado idempotente no startup; JWT HS256 com 7 dias armazenado em `localStorage.vault_token`.
- **Encryption-at-rest**: usuários/senhas dos projetos cifrados com Fernet (AES-128) antes de gravar no Mongo.
- **Health monitor**: loop assíncrono pinga todos os sites a cada 120s; ping imediato ao criar projeto; manual via `/projects/{id}/check` e `/projects/check-all`.
- **Hero action**: clique em ADMIN → abre admin_url em nova aba + copia senha para clipboard (login manual rápido).

## Core requirements (estáticos)
1. Autenticação obrigatória — 1 usuário, JWT.
2. CRUD de projetos com campos: nome, site_url, admin_url, username, password, category, icon_url, notes, color.
3. Health check online/offline contínuo + manual.
4. Cards colapsáveis (compactos por padrão, expandem ao clicar).
5. Botão SITE com sub-botão de copiar URL.
6. Botão ADMIN abre aba + copia senha.

## What's been implemented (2026-01)
- ✅ Backend completo (auth + CRUD + Fernet encryption + health check em background).
- ✅ Frontend completo: login terminal, dashboard control-room com stats, busca, filtros, modal CRUD, cards colapsáveis com cor de destaque, reveal/copy senha, abrir admin/site, copiar URL.
- ✅ Branding Donnas: logo no login, no dashboard, favicon e título da aba.
- ✅ Testing agent: 17/17 backend pytest + 14/14 frontend flows aprovados.

## What's been implemented (2026-02)
- ✅ Multi-tenant: usuários `donas`, `campanha` (módulo `vault`) e `concurso` (módulo `concursos`). Dados isolados por `user_id`.
- ✅ Módulo Vault reformulado em Data Table densa (`ProjectRow.jsx`) com coluna "Encerra" (deadline).
- ✅ Módulo Concursos: CRUD com colunas Nome, UF, Vagas, Encerramento, Dias, Tela Feita, Valor.
- ✅ Notificações browser + Web Audio API + Telegram Bot integration (`SettingsModal.jsx`, autofill-safe).
- ✅ Health monitor: polling 30s, retry, cooldown de 2h por alerta.
- ✅ Alertas diários Telegram de Concursos ≤ 2 dias do deadline.
- ✅ Tema light/dark (`ThemeContext.jsx`).
- ✅ Inputs de data com máscara `dd/mm/aaaa` (paste-friendly) substituindo `type="date"`.
- ✅ **[2026-02-28] Coluna "Prorrogado" (Sim/Não) em Concursos** — toggle inline igual "Tela Feita", persistido no backend (`prorrogado: bool`).
- ✅ **[2026-02-28] Bulk delete em Concursos** — checkboxes por linha + master checkbox + barra "N SELECIONADO(S) · EXCLUIR SELECIONADOS", endpoint `POST /api/concursos/bulk-delete`.
- ✅ **[2026-03-01] Coluna "Banca" em Concursos** — texto livre (FGV, Cebraspe, IBFC, VUNESP...), campo no modal, incluído na busca junto de nome/UF.
- ✅ **[2026-03-01] Cores nas Vagas** por faixa: `<500` cinza, `500–999` verde, `1000–1999` âmbar, `≥2000` vermelho bold. Números formatados com separador BR (1.500).
- ✅ **[2026-03-01] Assistente IA (Gemini 3.1 Pro via Emergent Universal Key)** — painel lateral direito com histórico persistente por usuário, contexto injetado com todos os concursos cadastrados. Endpoints: `POST /api/ai/chat`, `GET/DELETE /api/ai/history`. Coleção `ai_chats` no Mongo.
- ✅ **[2026-03-03] Refactor do backend** — `server.py` de 1013 linhas → 53 linhas. Split em `core.py`, `models.py`, `date_utils.py`, `telegram_service.py`, `seed.py` + `routers/{auth,settings,projects,concursos,ai}.py`. 35/35 pytest passa; comportamento 100% preservado.

## Decisões tomadas / descartadas
- ❌ **Auto-login via URL hash**: implementado e depois revertido por escolha do usuário (preferiu fluxo manual com clipboard).
- ❌ **Página /setup com snippet**: removida junto com o auto-login.
- ⚠️ **Badge "Made with Emergent"**: não removível via código (controle de plataforma). Removível apenas via plano específico/suporte Emergent ou deploy fora da plataforma.

## Backlog / Próximos passos
- **P1** — Import em massa: colar texto do bloco de notas e parsear projetos automaticamente.
- **P1** — Autopreencher modal do concurso a partir de texto colado do edital (IA extrai nome/banca/vagas/deadline).
- **P1** — Tags coloridas dedicadas + agrupamento visual por categoria.
- **P2** — Chips clicáveis nas respostas da IA (rola até linha + abre edição).
- **P2** — Stat "PRORROGADOS" no header do Concursos (contador dedicado).
- **P2** — Histórico de uptime 24h por projeto (mini gráfico).
- **P2** — Geração de QR code para login mobile rápido.
- **P2** — ESC fecha ConcursoModal (UX minor).
- **P3** — Backup/export criptografado do vault inteiro.
- **P3** — Multi-usuário com permissões por projeto.
- **P3** — Filtro por banca dedicado no Concursos.

## Files
- Backend: `/app/backend/server.py`, `/app/backend/.env`, `/app/backend/requirements.txt`
- Frontend: `/app/frontend/src/App.js`, `/app/frontend/src/pages/{LoginPage,Dashboard}.jsx`, `/app/frontend/src/components/{ProjectCard,ProjectModal}.jsx`, `/app/frontend/src/context/AuthContext.jsx`, `/app/frontend/src/lib/api.js`, `/app/frontend/src/index.css`
- Public: `/app/frontend/public/index.html`, `/app/frontend/public/donnas-logo.png`
- Design: `/app/design_guidelines.json`
- Credenciais: `/app/memory/test_credentials.md`
