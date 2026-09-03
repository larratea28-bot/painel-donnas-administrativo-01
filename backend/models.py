"""All Pydantic API models."""
from typing import List, Optional
from pydantic import BaseModel


# ---------- Auth ----------
class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
    username: str
    module: str = "vault"


# ---------- Concursos ----------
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


class Concurso(ConcursoBase):
    id: str
    days_remaining: int = 0
    expired: bool = False
    created_at: str
    updated_at: str


class BulkDeleteRequest(BaseModel):
    ids: List[str]


# ---------- AI ----------
class AiChatRequest(BaseModel):
    session_id: str
    message: str


# ---------- Telegram ----------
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


# ---------- Projects (Vault) ----------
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
