from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import os
import logging
import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional

import aiohttp
import bcrypt
import jwt
from cryptography.fernet import Fernet
from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field

# ---------- Config ----------
MONGO_URL = os.environ['MONGO_URL']
DB_NAME = os.environ['DB_NAME']
JWT_SECRET = os.environ['JWT_SECRET']
FERNET_KEY = os.environ['FERNET_KEY']
ADMIN_USERNAME = os.environ['ADMIN_USERNAME']
ADMIN_PASSWORD = os.environ['ADMIN_PASSWORD']
ADMIN2_USERNAME = os.environ.get('ADMIN2_USERNAME')
ADMIN2_PASSWORD = os.environ.get('ADMIN2_PASSWORD')
ADMIN3_USERNAME = os.environ.get('ADMIN3_USERNAME')
ADMIN3_PASSWORD = os.environ.get('ADMIN3_PASSWORD')
ADMIN3_MODULE = os.environ.get('ADMIN3_MODULE', 'concursos')
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 24 * 7  # 7 days for a personal tool
HEALTH_CHECK_INTERVAL = 30  # seconds
ALERT_1_AFTER_SEC = 0    # imediato — assim que detectar offline (após retry confirmar)
ALERT_2_AFTER_SEC = 180  # 3 minutes offline (confirmação)
ALERT_COOLDOWN_HOURS = 2 # nunca reenvia o mesmo alerta para o mesmo projeto dentro deste período
PING_RETRY_ATTEMPTS = 2  # nº de tentativas antes de marcar offline
PING_RETRY_DELAY = 10    # segundos entre tentativas
PING_TIMEOUT = 10        # timeout por tentativa
PING_USER_AGENT = "DonnasMonitor/1.0 (+https://boa-tarde-42.emergent.host)"
CONCURSO_DAYS_THRESHOLD = 2     # daily reminder starts at <= 2 days remaining
CONCURSO_CHECK_INTERVAL = 3600  # check deadlines every hour
BR_TZ_OFFSET_HOURS = -3         # Brazil/Brasília fixed offset for "today" calculation

fernet = Fernet(FERNET_KEY.encode())

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("vault")

app = FastAPI(title="Project Vault API")
api_router = APIRouter(prefix="/api")
bearer_scheme = HTTPBearer(auto_error=False)


# ---------- Crypto helpers ----------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def encrypt_str(value: Optional[str]) -> Optional[str]:
    if value is None or value == "":
        return None
    return fernet.encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_str(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        return fernet.decrypt(value.encode("utf-8")).decode("utf-8")
    except Exception:
        return None


def create_token(username: str) -> str:
    payload = {
        "sub": username,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


async def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)) -> str:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid user")
        user = await db.users.find_one({"username": username})
        if not user:
            raise HTTPException(status_code=401, detail="Invalid user")
        return username
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


# ---------- Models ----------
class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
    username: str
    module: str = "vault"


class ConcursoBase(BaseModel):
    name: str
    uf: str
    deadline: str  # YYYY-MM-DD
    vagas: Optional[int] = None
    banca: Optional[str] = None
    tela_feita: bool = False
    prorrogado: bool = False
    valor: Optional[float] = None


class ConcursoCreate(ConcursoBase):
    pass


class ConcursoUpdate(BaseModel):
    name: Optional[str] = None
    uf: Optional[str] = None
    deadline: Optional[str] = None
    vagas: Optional[int] = None
    banca: Optional[str] = None
    tela_feita: Optional[bool] = None
    prorrogado: Optional[bool] = None
    valor: Optional[float] = None


class BulkDeleteRequest(BaseModel):
    ids: List[str]


class AiChatRequest(BaseModel):
    session_id: str
    message: str


class Concurso(ConcursoBase):
    id: str
    days_remaining: int = 0
    expired: bool = False
    created_at: str
    updated_at: str


class TelegramSettings(BaseModel):
    enabled: bool = False
    bot_token: Optional[str] = None
    chat_id: Optional[str] = None
    has_token: bool = False  # convenience for frontend


class TelegramUpdate(BaseModel):
    enabled: Optional[bool] = None
    bot_token: Optional[str] = None
    chat_id: Optional[str] = None


class TelegramTestRequest(BaseModel):
    bot_token: Optional[str] = None
    chat_id: Optional[str] = None


class ProjectBase(BaseModel):
    name: str
    site_url: str
    admin_url: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    category: Optional[str] = None
    icon_url: Optional[str] = None
    notes: Optional[str] = None
    color: Optional[str] = "#10B981"
    deadline: Optional[str] = None  # YYYY-MM-DD (opcional, p/ contagem regressiva)


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    site_url: Optional[str] = None
    admin_url: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    category: Optional[str] = None
    icon_url: Optional[str] = None
    notes: Optional[str] = None
    color: Optional[str] = None
    deadline: Optional[str] = None


class Project(ProjectBase):
    id: str
    status: str = "unknown"  # online | offline | unknown
    last_checked: Optional[str] = None
    response_time_ms: Optional[int] = None
    http_status: Optional[int] = None
    offline_since: Optional[str] = None
    alert_1m_at: Optional[str] = None
    alert_3m_at: Optional[str] = None
    days_remaining: Optional[int] = None
    expired: bool = False
    created_at: str
    updated_at: str


# ---------- DB helpers ----------
def doc_to_project(doc: dict) -> Project:
    deadline = doc.get("deadline")
    days = _days_to(deadline) if deadline else None
    return Project(
        id=doc["id"],
        name=doc["name"],
        site_url=doc["site_url"],
        admin_url=doc.get("admin_url"),
        username=decrypt_str(doc.get("username_enc")),
        password=decrypt_str(doc.get("password_enc")),
        category=doc.get("category"),
        icon_url=doc.get("icon_url"),
        notes=doc.get("notes"),
        color=doc.get("color") or "#10B981",
        deadline=deadline,
        status=doc.get("status", "unknown"),
        last_checked=doc.get("last_checked"),
        response_time_ms=doc.get("response_time_ms"),
        http_status=doc.get("http_status"),
        offline_since=doc.get("offline_since"),
        alert_1m_at=doc.get("alert_1m_at"),
        alert_3m_at=doc.get("alert_3m_at"),
        days_remaining=days,
        expired=(days is not None and days < 0),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


# ---------- Auth routes ----------
@api_router.post("/auth/login", response_model=LoginResponse)
async def login(body: LoginRequest):
    user = await db.users.find_one({"username": body.username})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Usuário ou senha inválidos")
    token = create_token(user["username"])
    return LoginResponse(token=token, username=user["username"], module=user.get("module", "vault"))

@api_router.get("/auth/me")
async def me(current_user: str = Depends(get_current_user)):
    user = await db.users.find_one({"username": current_user})
    return {"username": current_user, "module": (user or {}).get("module", "vault")}


# ---------- Telegram settings (per-user) ----------
def telegram_doc_id(user_id: str) -> str:
    return f"telegram:{user_id}"


async def get_telegram_settings_doc(user_id: str) -> dict:
    doc = await db.settings.find_one({"_id": telegram_doc_id(user_id)})
    return doc or {}


@api_router.get("/settings/telegram", response_model=TelegramSettings)
async def get_telegram_settings(current_user: str = Depends(get_current_user)):
    doc = await get_telegram_settings_doc(current_user)
    return TelegramSettings(
        enabled=doc.get("enabled", False),
        bot_token=decrypt_str(doc.get("bot_token_enc")),  # devolve o token decifrado pro próprio dono
        chat_id=doc.get("chat_id"),
        has_token=bool(doc.get("bot_token_enc")),
    )


@api_router.put("/settings/telegram", response_model=TelegramSettings)
async def update_telegram_settings(body: TelegramUpdate, current_user: str = Depends(get_current_user)):
    existing = await get_telegram_settings_doc(current_user)
    updates = {}
    if body.enabled is not None:
        updates["enabled"] = body.enabled
    if body.chat_id is not None:
        updates["chat_id"] = body.chat_id.strip() or None
    if body.bot_token is not None:
        token = body.bot_token.strip()
        updates["bot_token_enc"] = encrypt_str(token) if token else None
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    if not existing:
        updates["_id"] = telegram_doc_id(current_user)
        await db.settings.insert_one(updates)
    else:
        await db.settings.update_one({"_id": telegram_doc_id(current_user)}, {"$set": updates})
    doc = await get_telegram_settings_doc(current_user)
    return TelegramSettings(
        enabled=doc.get("enabled", False),
        chat_id=doc.get("chat_id"),
        has_token=bool(doc.get("bot_token_enc")),
    )


@api_router.post("/settings/telegram/test")
async def test_telegram(body: TelegramTestRequest, current_user: str = Depends(get_current_user)):
    token = body.bot_token
    chat_id = body.chat_id
    if not token or not chat_id:
        doc = await get_telegram_settings_doc(current_user)
        token = token or decrypt_str(doc.get("bot_token_enc"))
        chat_id = chat_id or doc.get("chat_id")
    if not token or not chat_id:
        raise HTTPException(status_code=400, detail="Bot token e chat_id são obrigatórios")
    ok, info = await send_telegram_message(
        token, chat_id,
        f"<b>✅ Administrativo Donnas</b>\nConexão de teste OK para <b>{current_user}</b>."
    )
    if not ok:
        raise HTTPException(status_code=400, detail=f"Falha Telegram: {info}")
    return {"ok": True, "info": info}


async def send_telegram_message(bot_token: str, chat_id: str, html_text: str) -> tuple[bool, str]:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": html_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    timeout = aiohttp.ClientTimeout(total=10)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, json=payload) as resp:
                data = await resp.json()
                if data.get("ok"):
                    return True, "delivered"
                return False, str(data.get("description") or data)
    except Exception as e:
        return False, str(e)


async def notify_telegram_alert(project: dict, level: int):
    user_id = project.get("user_id")
    if not user_id:
        return
    doc = await get_telegram_settings_doc(user_id)
    if not doc.get("enabled"):
        return
    token = decrypt_str(doc.get("bot_token_enc"))
    chat_id = doc.get("chat_id")
    if not token or not chat_id:
        return
    name = project.get("name", "?")
    url = project.get("site_url", "")
    admin_url = project.get("admin_url")
    if level >= 2:
        emoji = "🚨"
        title = "AINDA OFFLINE"
        detail = "Site permanece fora do ar há <b>3 minutos</b>."
    else:
        emoji = "⚠️"
        title = "SITE FORA DO AR"
        detail = "Site offline detectado agora."
    parts = [
        f"{emoji} <b>{title}</b>",
        f"📌 <b>{name}</b>",
        detail,
        f"🔗 {url}",
    ]
    if admin_url:
        parts.append(f"🔐 {admin_url}")
    msg = "\n".join(parts)
    ok, info = await send_telegram_message(token, chat_id, msg)
    if not ok:
        logger.warning(f"telegram alert failed for {name}: {info}")


async def notify_telegram_new_project(project: dict):
    user_id = project.get("user_id")
    if not user_id:
        return
    doc = await get_telegram_settings_doc(user_id)
    if not doc.get("enabled"):
        return
    token = decrypt_str(doc.get("bot_token_enc"))
    chat_id = doc.get("chat_id")
    if not token or not chat_id:
        return
    parts = [
        "🆕 <b>NOVO SITE ADICIONADO</b>",
        f"📌 <b>{project.get('name', '?')}</b>",
    ]
    if project.get("site_url"):
        parts.append(f"🔗 {project['site_url']}")
    if project.get("admin_url"):
        parts.append(f"🔐 {project['admin_url']}")
    if project.get("category"):
        parts.append(f"🏷️ {project['category']}")
    if project.get("notes"):
        notes = project["notes"][:200]
        parts.append(f"📝 {notes}")
    msg = "\n".join(parts)
    ok, info = await send_telegram_message(token, chat_id, msg)
    if not ok:
        logger.warning(f"telegram new-project failed for {project.get('name')}: {info}")


# ---------- Project routes ----------
@api_router.get("/projects", response_model=List[Project])
async def list_projects(current_user: str = Depends(get_current_user)):
    docs = await db.projects.find({"user_id": current_user}, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return [doc_to_project(d) for d in docs]


@api_router.post("/projects", response_model=Project)
async def create_project(body: ProjectCreate, current_user: str = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        "user_id": current_user,
        "name": body.name,
        "site_url": body.site_url,
        "admin_url": body.admin_url,
        "username_enc": encrypt_str(body.username),
        "password_enc": encrypt_str(body.password),
        "category": body.category,
        "icon_url": body.icon_url,
        "notes": body.notes,
        "color": body.color or "#10B981",
        "deadline": body.deadline or None,
        "status": "unknown",
        "last_checked": None,
        "response_time_ms": None,
        "http_status": None,
        "created_at": now,
        "updated_at": now,
    }
    await db.projects.insert_one(doc)
    # kick off an immediate check (non-blocking)
    asyncio.create_task(check_project_status(doc["id"]))
    # notify Telegram about new project (non-blocking)
    asyncio.create_task(notify_telegram_new_project(doc))
    return doc_to_project(doc)


@api_router.put("/projects/{project_id}", response_model=Project)
async def update_project(project_id: str, body: ProjectUpdate, current_user: str = Depends(get_current_user)):
    existing = await db.projects.find_one({"id": project_id, "user_id": current_user}, {"_id": 0})
    if not existing:
        raise HTTPException(status_code=404, detail="Projeto não encontrado")
    updates = {}
    for field in ["name", "site_url", "admin_url", "category", "icon_url", "notes", "color", "deadline"]:
        val = getattr(body, field)
        if val is not None:
            updates[field] = val
    if body.username is not None:
        updates["username_enc"] = encrypt_str(body.username)
    if body.password is not None:
        updates["password_enc"] = encrypt_str(body.password)
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.projects.update_one({"id": project_id, "user_id": current_user}, {"$set": updates})
    doc = await db.projects.find_one({"id": project_id, "user_id": current_user}, {"_id": 0})
    return doc_to_project(doc)


@api_router.delete("/projects/{project_id}")
async def delete_project(project_id: str, current_user: str = Depends(get_current_user)):
    res = await db.projects.delete_one({"id": project_id, "user_id": current_user})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Projeto não encontrado")
    return {"ok": True}


@api_router.post("/projects/{project_id}/check", response_model=Project)
async def manual_check(project_id: str, current_user: str = Depends(get_current_user)):
    existing = await db.projects.find_one({"id": project_id, "user_id": current_user})
    if not existing:
        raise HTTPException(status_code=404, detail="Projeto não encontrado")
    await check_project_status(project_id)
    doc = await db.projects.find_one({"id": project_id, "user_id": current_user}, {"_id": 0})
    return doc_to_project(doc)


@api_router.post("/projects/check-all")
async def check_all(current_user: str = Depends(get_current_user)):
    await run_health_check_cycle(user_id=current_user)
    return {"ok": True}


# ---------- Health check engine ----------
async def check_project_status(project_id: str):
    doc = await db.projects.find_one({"id": project_id}, {"_id": 0})
    if not doc:
        return
    new_status, response_time_ms, http_status = await ping_url(doc["site_url"])
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    # Re-fetch latest doc state after the (potentially long) ping with retry,
    # to avoid races with other concurrent checks updating alert timestamps.
    fresh = await db.projects.find_one({"id": project_id}, {"_id": 0})
    if not fresh:
        return
    doc = fresh

    updates = {
        "status": new_status,
        "last_checked": now_iso,
        "response_time_ms": response_time_ms,
        "http_status": http_status,
    }

    # ---- Alert state machine (with cooldown to prevent spam on flapping sites) ----
    fire_levels = []
    cooldown = timedelta(hours=ALERT_COOLDOWN_HOURS)

    if new_status == "offline":
        offline_since_str = doc.get("offline_since")
        if not offline_since_str:
            offline_since = now
            updates["offline_since"] = now_iso
        else:
            offline_since = datetime.fromisoformat(offline_since_str)

        elapsed_sec = (now - offline_since).total_seconds()

        last_a1 = doc.get("alert_1m_at")
        can_fire_1 = (not last_a1) or (now - datetime.fromisoformat(last_a1)) >= cooldown
        if elapsed_sec >= ALERT_1_AFTER_SEC and can_fire_1:
            updates["alert_1m_at"] = now_iso
            fire_levels.append(1)

        last_a3 = doc.get("alert_3m_at")
        can_fire_3 = (not last_a3) or (now - datetime.fromisoformat(last_a3)) >= cooldown
        if elapsed_sec >= ALERT_2_AFTER_SEC and can_fire_3:
            updates["alert_3m_at"] = now_iso
            fire_levels.append(2)
    else:
        # Online — clear offline_since but KEEP alert_*_at as last-fired timestamps for cooldown.
        if doc.get("offline_since"):
            updates["offline_since"] = None

    await db.projects.update_one({"id": project_id}, {"$set": updates})

    for lvl in fire_levels:
        asyncio.create_task(notify_telegram_alert(doc, lvl))


async def _ping_once(url: str) -> tuple[str, Optional[int], Optional[int]]:
    """Single GET attempt. Returns (status_label, elapsed_ms, http_status)."""
    timeout = aiohttp.ClientTimeout(total=PING_TIMEOUT)
    headers = {"User-Agent": PING_USER_AGENT}
    start = datetime.now(timezone.utc)
    try:
        async with aiohttp.ClientSession(timeout=timeout, trust_env=False, headers=headers) as session:
            async with session.get(url, allow_redirects=True, ssl=False) as resp:
                elapsed = int((datetime.now(timezone.utc) - start).total_seconds() * 1000)
                status_label = "online" if 200 <= resp.status < 500 else "offline"
                return status_label, elapsed, resp.status
    except Exception as e:
        logger.info(f"ping attempt failed for {url}: {e}")
        return "offline", None, None


async def ping_url(url: str) -> tuple[str, Optional[int], Optional[int]]:
    """Ping with retry: only marks offline after PING_RETRY_ATTEMPTS consecutive failures."""
    if not url:
        return "unknown", None, None
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    last_result = ("offline", None, None)
    for attempt in range(1, PING_RETRY_ATTEMPTS + 1):
        result = await _ping_once(url)
        last_result = result
        if result[0] == "online":
            return result  # success, no need to retry
        if attempt < PING_RETRY_ATTEMPTS:
            logger.info(f"retry {attempt}/{PING_RETRY_ATTEMPTS} for {url} in {PING_RETRY_DELAY}s")
            await asyncio.sleep(PING_RETRY_DELAY)
    return last_result


async def run_health_check_cycle(user_id: Optional[str] = None):
    query = {"user_id": user_id} if user_id else {}
    docs = await db.projects.find(query, {"_id": 0, "id": 1, "site_url": 1}).to_list(1000)
    await asyncio.gather(*[check_project_status(d["id"]) for d in docs], return_exceptions=True)


async def health_check_loop():
    while True:
        try:
            await run_health_check_cycle()
        except Exception as e:
            logger.exception(f"health loop error: {e}")
        await asyncio.sleep(HEALTH_CHECK_INTERVAL)


async def _seed_user(username: str, password: str, module: str = "vault"):
    existing = await db.users.find_one({"username": username})
    if existing is None:
        await db.users.insert_one({
            "username": username,
            "password_hash": hash_password(password),
            "module": module,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        logger.info(f"user '{username}' seeded (module={module})")
    else:
        updates = {}
        if not verify_password(password, existing["password_hash"]):
            updates["password_hash"] = hash_password(password)
        if existing.get("module") != module:
            updates["module"] = module
        if updates:
            await db.users.update_one({"username": username}, {"$set": updates})
            logger.info(f"user '{username}' updated from .env ({list(updates.keys())})")


# ---------- Concursos ----------
def _br_today():
    """Return today's date in Brazil timezone (UTC-3, no DST)."""
    now_br = datetime.now(timezone.utc) + timedelta(hours=BR_TZ_OFFSET_HOURS)
    return now_br.date()


def _days_to(deadline_str: str) -> int:
    """Days from BR today to deadline. Negative if past."""
    from datetime import date as date_type
    try:
        deadline = date_type.fromisoformat(deadline_str)
        return (deadline - _br_today()).days
    except Exception:
        return 0


def _doc_to_concurso(doc: dict) -> Concurso:
    days = _days_to(doc.get("deadline", ""))
    return Concurso(
        id=doc["id"],
        name=doc["name"],
        uf=doc.get("uf", ""),
        deadline=doc.get("deadline", ""),
        vagas=doc.get("vagas"),
        banca=doc.get("banca"),
        tela_feita=doc.get("tela_feita", False),
        prorrogado=doc.get("prorrogado", False),
        valor=doc.get("valor"),
        days_remaining=days,
        expired=days < 0,
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


@api_router.get("/concursos", response_model=List[Concurso])
async def list_concursos(current_user: str = Depends(get_current_user)):
    docs = await db.concursos.find({"user_id": current_user}, {"_id": 0}).sort("deadline", 1).to_list(1000)
    return [_doc_to_concurso(d) for d in docs]


@api_router.post("/concursos", response_model=Concurso)
async def create_concurso(body: ConcursoCreate, current_user: str = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        "user_id": current_user,
        "name": body.name.strip(),
        "uf": (body.uf or "").strip(),
        "deadline": body.deadline,
        "vagas": body.vagas,
        "banca": (body.banca or "").strip() or None,
        "tela_feita": bool(body.tela_feita),
        "prorrogado": bool(body.prorrogado),
        "valor": body.valor,
        "last_daily_reminder_date": None,
        "created_at": now,
        "updated_at": now,
    }
    await db.concursos.insert_one(doc)
    return _doc_to_concurso(doc)


@api_router.put("/concursos/{cid}", response_model=Concurso)
async def update_concurso(cid: str, body: ConcursoUpdate, current_user: str = Depends(get_current_user)):
    existing = await db.concursos.find_one({"id": cid, "user_id": current_user})
    if not existing:
        raise HTTPException(status_code=404, detail="Concurso não encontrado")
    updates = {}
    for f in ["name", "uf", "deadline", "vagas", "banca", "tela_feita", "prorrogado", "valor"]:
        val = getattr(body, f)
        if val is not None:
            updates[f] = val
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.concursos.update_one({"id": cid, "user_id": current_user}, {"$set": updates})
    doc = await db.concursos.find_one({"id": cid, "user_id": current_user}, {"_id": 0})
    return _doc_to_concurso(doc)


@api_router.delete("/concursos/{cid}")
async def delete_concurso(cid: str, current_user: str = Depends(get_current_user)):
    res = await db.concursos.delete_one({"id": cid, "user_id": current_user})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Concurso não encontrado")
    return {"ok": True}


@api_router.post("/concursos/bulk-delete")
async def bulk_delete_concursos(body: BulkDeleteRequest, current_user: str = Depends(get_current_user)):
    if not body.ids:
        return {"deleted": 0}
    res = await db.concursos.delete_many({"id": {"$in": body.ids}, "user_id": current_user})
    return {"deleted": res.deleted_count}


# ---------- AI Assistant (Gemini 3.1 Pro via Emergent Universal Key) ----------
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")


def _build_concursos_context(docs: list) -> str:
    """Compact concursos snapshot for the AI system prompt."""
    if not docs:
        return "(usuário ainda não cadastrou nenhum concurso)"
    lines = []
    today = _br_today()
    for c in docs:
        days = _days_to(c.get("deadline", ""))
        status = "ENCERRADO" if days < 0 else f"{days}d restantes"
        lines.append(
            f"- {c.get('name','?')} | UF: {c.get('uf','—')} | Banca: {c.get('banca') or '—'} "
            f"| Vagas: {c.get('vagas') if c.get('vagas') is not None else '—'} "
            f"| Encerra: {c.get('deadline','—')} ({status}) "
            f"| Valor inscrição: R$ {c.get('valor')} "
            f"| Tela feita: {'sim' if c.get('tela_feita') else 'não'} "
            f"| Prorrogado: {'sim' if c.get('prorrogado') else 'não'}"
        )
    return f"Hoje é {today.isoformat()} (BR). Concursos cadastrados pelo usuário:\n" + "\n".join(lines)


@api_router.post("/ai/chat")
async def ai_chat(body: AiChatRequest, current_user: str = Depends(get_current_user)):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(status_code=500, detail="EMERGENT_LLM_KEY não configurada")
    if not body.message or not body.message.strip():
        raise HTTPException(status_code=400, detail="Mensagem vazia")

    # Load user's concursos as context
    docs = await db.concursos.find({"user_id": current_user}, {"_id": 0}).sort("deadline", 1).to_list(1000)
    context = _build_concursos_context(docs)

    system_msg = (
        "Você é o assistente de concursos do painel 'Administrativo Donnas'. "
        "Responda sempre em português (pt-BR), de forma direta e objetiva. "
        "Use SOMENTE os dados abaixo como fonte de verdade sobre os concursos do usuário — "
        "se algo não estiver na lista, diga que não consta no cadastro. "
        "Quando fizer sentido, formate respostas como listas com marcadores curtos.\n\n"
        f"=== DADOS DOS CONCURSOS ===\n{context}\n=== FIM DOS DADOS ==="
    )

    # Load previous history for this session (in-memory conversation via LlmChat needs re-hydration)
    history_doc = await db.ai_chats.find_one({"session_id": body.session_id, "user_id": current_user})
    history = (history_doc or {}).get("messages", [])

    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"emergentintegrations indisponível: {e}")

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"{current_user}:{body.session_id}",
        system_message=system_msg,
    ).with_model("gemini", "gemini-3.1-pro-preview")

    # Replay short history so model has memory across requests
    for m in history[-20:]:
        if m.get("role") == "user":
            try:
                await chat.send_message(UserMessage(text=m["content"]))
            except Exception:
                break

    try:
        reply = await chat.send_message(UserMessage(text=body.message.strip()))
    except Exception as e:
        logger.exception("ai_chat failed")
        raise HTTPException(status_code=502, detail=f"Falha no assistente: {e}")

    reply_text = reply if isinstance(reply, str) else str(reply)
    now = datetime.now(timezone.utc).isoformat()
    new_messages = history + [
        {"role": "user", "content": body.message.strip(), "ts": now},
        {"role": "assistant", "content": reply_text, "ts": now},
    ]
    await db.ai_chats.update_one(
        {"session_id": body.session_id, "user_id": current_user},
        {"$set": {"messages": new_messages, "updated_at": now},
         "$setOnInsert": {"created_at": now}},
        upsert=True,
    )
    return {"reply": reply_text, "session_id": body.session_id}


@api_router.get("/ai/history")
async def ai_history(session_id: str, current_user: str = Depends(get_current_user)):
    doc = await db.ai_chats.find_one({"session_id": session_id, "user_id": current_user}, {"_id": 0})
    return {"messages": (doc or {}).get("messages", [])}


@api_router.delete("/ai/history")
async def ai_history_clear(session_id: str, current_user: str = Depends(get_current_user)):
    await db.ai_chats.delete_one({"session_id": session_id, "user_id": current_user})
    return {"ok": True}


async def notify_concurso_reminder(concurso_doc: dict, days_remaining: int):
    user_id = concurso_doc.get("user_id")
    if not user_id:
        return
    tdoc = await get_telegram_settings_doc(user_id)
    if not tdoc.get("enabled"):
        return
    token = decrypt_str(tdoc.get("bot_token_enc"))
    chat_id = tdoc.get("chat_id")
    if not token or not chat_id:
        return
    name = concurso_doc.get("name", "?")
    uf = concurso_doc.get("uf", "")
    deadline = concurso_doc.get("deadline", "")
    try:
        dl_br = datetime.fromisoformat(deadline).strftime("%d/%m/%Y") if deadline else ""
    except Exception:
        dl_br = deadline
    if days_remaining == 0:
        head = "🔴 <b>ÚLTIMO DIA</b> de inscrição"
    elif days_remaining == 1:
        head = "🟠 <b>FALTA 1 DIA</b> para encerrar"
    else:
        head = f"🟡 <b>FALTAM {days_remaining} DIAS</b> para encerrar"
    parts = [head, f"📌 <b>{name}</b>"]
    if uf:
        parts.append(f"📍 {uf}")
    if dl_br:
        parts.append(f"📅 Encerra em {dl_br}")
    msg = "\n".join(parts)
    ok, info = await send_telegram_message(token, chat_id, msg)
    if not ok:
        logger.warning(f"concurso reminder failed for {name}: {info}")


async def run_concursos_reminder_cycle():
    """For each concurso with <= CONCURSO_DAYS_THRESHOLD remaining and not yet expired,
    fire a Telegram reminder once per day."""
    today = _br_today()
    today_iso = today.isoformat()
    cursor = db.concursos.find({}, {"_id": 0})
    async for c in cursor:
        days = _days_to(c.get("deadline", ""))
        if days < 0 or days > CONCURSO_DAYS_THRESHOLD:
            continue
        last_reminder = c.get("last_daily_reminder_date")
        if last_reminder == today_iso:
            continue
        await db.concursos.update_one({"id": c["id"]}, {"$set": {"last_daily_reminder_date": today_iso}})
        asyncio.create_task(notify_concurso_reminder(c, days))


async def concursos_reminder_loop():
    while True:
        try:
            await run_concursos_reminder_cycle()
        except Exception as e:
            logger.exception(f"concursos loop error: {e}")
        await asyncio.sleep(CONCURSO_CHECK_INTERVAL)


# Seed list — only inserted if user has no concursos yet
CONCURSOS_SEED = [
    ("Assembleia Legislativa do Ceará (ALECE)", "CE", "2026-06-13", True),
    ("Prefeitura de Barcarena", "PA", "2026-06-30", False),
    ("IBGE", "Nacional", "2026-07-01", True),
    ("PND - Programa Nacional de Desenvolvimento", "Nacional", "2026-07-03", True),
    ("Prefeitura de Araguaína", "TO", "2026-07-06", False),
    ("Prefeitura de Carolina", "MA", "2026-07-06", False),
    ("Polícia Militar (PM ES)", "ES", "2026-07-08", True),
    ("SEDES DF", "DF", "2026-07-13", False),
    ("Prefeitura de Altos", "PI", "2026-07-13", False),
    ("Prefeitura de Campina Grande", "PB", "2026-07-13", True),
    ("Polícia Militar (PM SP)", "SP", "2026-07-15", False),
    ("Residência ENARE 2026", "Nacional", "2026-07-15", True),
    ("Prefeitura de Ipatinga", "MG", "2026-07-17", False),
    ("Prefeitura de Bom Repouso", "MG", "2026-07-20", False),
    ("Prefeitura de Ubatuba", "SP", "2026-07-20", False),
    ("Corpo de Bombeiros Militar (CBM AL)", "AL", "2026-07-21", False),
    ("Prefeitura de Saquarema", "RJ", "2026-07-21", False),
    ("Polícia Militar (PM PI)", "PI", "2026-07-22", False),
    ("Prefeitura de Minaçu", "GO", "2026-07-27", False),
    ("Prefeitura de Volta Redonda", "RJ", "2026-07-27", False),
    ("Prefeitura de Paracatu", "MG", "2026-08-25", False),
    ("Secretaria de Estado de Saúde (SES AL)", "AL", "2026-08-26", False),
]


async def seed_concursos_if_empty(user_id: str):
    count = await db.concursos.count_documents({"user_id": user_id})
    if count > 0:
        return
    now = datetime.now(timezone.utc).isoformat()
    bulk = [
        {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "name": n,
            "uf": uf,
            "deadline": dl,
            "tela_feita": tf,
            "valor": None,
            "last_daily_reminder_date": None,
            "created_at": now,
            "updated_at": now,
        }
        for (n, uf, dl, tf) in CONCURSOS_SEED
    ]
    await db.concursos.insert_many(bulk)
    logger.info(f"seeded {len(bulk)} concursos for user '{user_id}'")


@app.on_event("startup")
async def startup():
    # seed admin users idempotently
    await _seed_user(ADMIN_USERNAME, ADMIN_PASSWORD, "vault")
    if ADMIN2_USERNAME and ADMIN2_PASSWORD:
        await _seed_user(ADMIN2_USERNAME, ADMIN2_PASSWORD, "vault")
    if ADMIN3_USERNAME and ADMIN3_PASSWORD:
        await _seed_user(ADMIN3_USERNAME, ADMIN3_PASSWORD, ADMIN3_MODULE)
        await seed_concursos_if_empty(ADMIN3_USERNAME)

    # backfill module on existing users without it
    await db.users.update_many(
        {"module": {"$exists": False}},
        {"$set": {"module": "vault"}},
    )

    await db.users.create_index("username", unique=True)
    await db.projects.create_index("created_at")
    await db.projects.create_index("user_id")
    await db.concursos.create_index("user_id")
    await db.concursos.create_index("deadline")

    # Backfill: projects without user_id belong to the original admin
    bf = await db.projects.update_many(
        {"user_id": {"$exists": False}},
        {"$set": {"user_id": ADMIN_USERNAME}},
    )
    if bf.modified_count:
        logger.info(f"backfilled {bf.modified_count} projects to user '{ADMIN_USERNAME}'")

    # Migrate legacy single Telegram doc (_id="telegram") to per-user (_id="telegram:donas")
    legacy = await db.settings.find_one({"_id": "telegram"})
    if legacy:
        new_id = telegram_doc_id(ADMIN_USERNAME)
        already = await db.settings.find_one({"_id": new_id})
        if not already:
            legacy["_id"] = new_id
            await db.settings.insert_one(legacy)
            logger.info(f"migrated legacy telegram settings to '{new_id}'")
        await db.settings.delete_one({"_id": "telegram"})

    # spawn the periodic health check + concursos reminders
    asyncio.create_task(health_check_loop())
    asyncio.create_task(concursos_reminder_loop())
    logger.info("background loops started")


@app.on_event("shutdown")
async def shutdown():
    client.close()


@api_router.get("/")
async def root():
    return {"message": "Project Vault API", "ok": True}


app.include_router(api_router)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=False,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
