# Project Vault — PRD

## Problem statement (original, PT-BR)
> "boa tarde, vamos de projeto novo... tenho varios sites, projetos feitos. todos os projetos tem um painel adm com login e senha. eu salvo tudo em um bloco de notas kkkk muito amador, gostaria de você criar um painel para adicionar cada site, esse painel vai ser responsável por quando eu clicar em cada projeto ele vai abrir uma aba já, se for um clico no painel adm desse site, se der ja abra uma aba logando no painel desse site. quero algo top, bonito diferente. esse projeto vai ter autenticação. login: donas senha: Seinao10@@ — não esquece de ficar consultando cada link cadastrado, se tiver online mostrar online, se tiver off mostrará offline"

## User persona
- Solo developer/maker que mantém vários sites próprios (com painéis admin via login simples) e atualmente guarda tudo num bloco de notas. Quer um cofre/launcher central para abrir cada projeto e seu admin com 1 clique.

## Architecture
- **Stack**: FastAPI + MongoDB (backend), React 19 + Tailwind/CSS (frontend), Axios w/ Bearer token JWT, sonner toasts.
- **Auth**: single hardcoded admin (`donas` / `Seinao10@@`), seeded idempotente no startup; JWT HS256 com 7 dias de validade armazenado em `localStorage.vault_token`.
- **Encryption-at-rest**: usuários/senhas dos projetos são criptografados com Fernet (AES-128) antes de gravar no Mongo (`username_enc`, `password_enc`).
- **Health monitor**: loop assíncrono em background pinga todos os sites a cada 120s; cria task imediata ao criar um projeto; endpoint manual `/projects/{id}/check` e `/projects/check-all`.
- **One-click ADMIN**: abre `admin_url` em nova aba via `window.open` E grava a senha no clipboard via `navigator.clipboard.writeText` — toast confirma "credenciais copiadas".

## Core requirements (estáticos)
1. Autenticação obrigatória — 1 usuário, encrypted.
2. CRUD de projetos com campos: nome, site_url, admin_url, username, password, category, icon_url, notes, color.
3. Health check online/offline contínuo + manual.
4. Hero action: abrir admin + copiar senha em um clique.
5. Design dark terminal/command-center (Space Mono + JetBrains Mono, badges `[ ONLINE ]` pulsantes).

## What's been implemented (2026-01)
- Backend completo (auth + CRUD + encryption + health check em background).
- Frontend completo (login terminal, dashboard control-room com stats, busca, filtros, modal CRUD, cards com cor de destaque, reveal/copy senha, abrir admin/site).
- Testing agent: 17/17 backend pytest + 14/14 frontend flows aprovados.

## Backlog / próximos passos
- **P1** — Import em massa: colar texto do bloco de notas e gerar projetos automaticamente (parser inteligente).
- **P1** — Tags coloridas dedicadas + agrupamento visual por categoria.
- **P2** — Histórico de uptime (gráfico de 24h por projeto).
- **P2** — Notificação (Telegram/Email/Webhook) quando um site cair.
- **P2** — Geração de QR code para cada login (acesso mobile rápido).
- **P3** — Suporte multi-usuário com permissões por projeto.
- **P3** — Backup/export criptografado (JSON cifrado) do vault inteiro.

## Files
- Backend: `/app/backend/server.py`, `/app/backend/.env`, `/app/backend/requirements.txt`
- Frontend: `/app/frontend/src/App.js`, `/app/frontend/src/pages/{LoginPage,Dashboard}.jsx`, `/app/frontend/src/components/{ProjectCard,ProjectModal}.jsx`, `/app/frontend/src/context/AuthContext.jsx`, `/app/frontend/src/lib/api.js`, `/app/frontend/src/index.css`
- Design: `/app/design_guidelines.json`
- Credenciais: `/app/memory/test_credentials.md`
