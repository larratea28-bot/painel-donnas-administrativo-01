"""Core infrastructure: env vars, DB client, logger, crypto helpers, JWT auth."""
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import os
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

import bcrypt
import jwt
from cryptography.fernet import Fernet
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from motor.motor_asyncio import AsyncIOMotorClient

# ---------- Env / Config ----------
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
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY', '')
CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '*').split(',')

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

# ---------- Singletons ----------
fernet = Fernet(FERNET_KEY.encode())
client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("vault")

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
