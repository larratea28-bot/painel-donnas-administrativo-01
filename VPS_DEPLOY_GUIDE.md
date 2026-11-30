# Administrativo Donnas — Guia de Deploy em VPS

## Stack
- **Backend**: FastAPI + Motor (MongoDB async), porta **8001** (`uvicorn server:app`)
- **Frontend**: React 19 (create-react-app/craco), porta **3000**, build estático via `yarn build`
- **Banco**: MongoDB (motor), banco `test_database`
- **Python**: 3.11 · Node: 18+/20+ (yarn)

## Estrutura
```
backend/
  server.py            # entrypoint (53 linhas) — monta routers + lifespan
  core.py              # env, DB, JWT, Fernet, get_current_user
  models.py            # todos os Pydantic models
  date_utils.py        # datas em timezone BR
  telegram_service.py  # envio Telegram + settings por usuário
  seed.py              # seed idempotente de usuários + migrações
  routers/             # auth, settings, projects, concursos, ai
frontend/
  src/                 # React (Tailwind + CSS custom)
```

## Usuários / Logins (seed automático no startup, via .env)
| Usuário    | Senha        | Módulo    | Acesso                                  |
|------------|--------------|-----------|-----------------------------------------|
| `donas`    | `Seinao10@@` | vault     | Cofre de sites (CRUD + monitoramento)   |
| `campanha` | `Seinao10@@` | vault     | Cofre de sites (dados isolados)         |
| `concurso` | `Seinao10@@` | concursos | Tabela de concursos + IA + bulk delete  |

- Login via **POST /api/auth/login** `{username, password}` → retorna JWT (Bearer, HS256, expira em 7 dias).
- Multi-tenant: todos os dados filtrados por `user_id`. `concurso` NÃO enxerga nada de `donas`/`campanha` e vice-versa.

## Variáveis de ambiente — backend/.env (OBRIGATÓRIAS, não vão pro GitHub)
```env
MONGO_URL="mongodb://localhost:27017"
DB_NAME="test_database"
CORS_ORIGINS="*"
JWT_SECRET="19d4041e3a532f0b00b16eebf1e6eb255b0d452f7db96003127767e429053237"
FERNET_KEY="_fNIz59kGNFC9A9BBBDwysH0CnBjIYy0GKsbrCfpwuk="
ADMIN_USERNAME="donas"
ADMIN_PASSWORD="Seinao10@@"
ADMIN2_USERNAME="campanha"
ADMIN2_PASSWORD="Seinao10@@"
ADMIN3_USERNAME="concurso"
ADMIN3_PASSWORD="Seinao10@@"
ADMIN3_MODULE="concursos"
EMERGENT_LLM_KEY=sk-emergent-84c930c73A453C3510
```
> ⚠️ **FERNET_KEY**: se mudar, todas as senhas criptografadas de projetos + tokens Telegram salvos ficam ilegíveis. Manter a mesma chave para preservar dados migrados.
> ⚠️ **EMERGENT_LLM_KEY**: só funciona dentro da plataforma Emergent (proxy interno). **Na VPS o chat IA vai falhar.** Para manter a IA fora da Emergent, troque por uma chave Gemini própria e ajuste `routers/ai.py` (biblioteca `emergentintegrations` → SDK oficial `google-generativeai`) ou remova a feature.

## Variáveis de ambiente — frontend/.env
```env
REACT_APP_BACKEND_URL="https://SEU-DOMINIO-OU-IP-VPS"
```
Toda chamada de API usa `{REACT_APP_BACKEND_URL}/api/...`.

## Roteamento em produção (nginx/reverse proxy)
- `/api/*` → `127.0.0.1:8001` (backend)
- `/*` → build estático do React (`frontend/build`) ou porta 3000 em dev

## Endpoints principais
```
POST   /api/auth/login
GET    /api/auth/me
GET/POST/PUT/DELETE  /api/projects[/{id}]
POST   /api/projects/{id}/check   POST /api/projects/check-all
GET/POST/PUT/DELETE  /api/concursos[/{id}]
POST   /api/concursos/bulk-delete
GET/PUT  /api/settings/telegram   POST /api/settings/telegram/test
POST   /api/ai/chat   GET/DELETE /api/ai/history?session_id=
```

## Processos de fundo (iniciados no startup)
1. **health_check_loop** — pinga sites do vault a cada 30s (2 retries, cooldown de alerta 2h)
2. **concursos_reminder_loop** — a cada 1h verifica deadlines ≤ 2 dias e dispara Telegram (1x/dia)

## Telegram
- Bot token + chat_id configurados **via UI** (botão ⚙️ no painel), criptografados por usuário no Mongo (`settings` collection). Não depende de env var.
- Para o bot funcionar na VPS: precisa apenas de acesso HTTPS de saída para `api.telegram.org`.

## Coleções Mongo
`users` · `projects` · `concursos` · `settings` · `ai_chats`

## Dependências
- Backend: `pip install -r backend/requirements.txt` (inclui `emergentintegrations` via index extra: `--extra-index-url https://d33sy5i8bnduwe.cloudfront.net/simple/`)
- Frontend: `yarn install && yarn build` (não usar npm)

## Migração de dados (opcional)
Se quiser levar os dados atuais: `mongodump --db test_database` na Emergent → `mongorestore` na VPS. Manter a mesma `FERNET_KEY` no .env da VPS.
