"""Projects (Vault) endpoints + background health-check loop."""
import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional

import aiohttp
from fastapi import APIRouter, HTTPException, Depends

from core import (
    db, logger, encrypt_str, decrypt_str, get_current_user,
    HEALTH_CHECK_INTERVAL, ALERT_1_AFTER_SEC, ALERT_2_AFTER_SEC,
    ALERT_COOLDOWN_HOURS, PING_RETRY_ATTEMPTS, PING_RETRY_DELAY,
    PING_TIMEOUT, PING_USER_AGENT,
)
from models import Project, ProjectCreate, ProjectUpdate
from date_utils import days_to
from telegram_service import notify_telegram_alert, notify_telegram_new_project

router = APIRouter(prefix="/projects", tags=["projects"])


# ---------- DB helpers ----------
def doc_to_project(doc: dict) -> Project:
    deadline = doc.get("deadline")
    days = days_to(deadline) if deadline else None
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


# ---------- Routes ----------
@router.get("", response_model=List[Project])
async def list_projects(current_user: str = Depends(get_current_user)):
    docs = await db.projects.find({"user_id": current_user}, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return [doc_to_project(d) for d in docs]


@router.post("", response_model=Project)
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


@router.put("/{project_id}", response_model=Project)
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


@router.delete("/{project_id}")
async def delete_project(project_id: str, current_user: str = Depends(get_current_user)):
    res = await db.projects.delete_one({"id": project_id, "user_id": current_user})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Projeto não encontrado")
    return {"ok": True}


@router.post("/{project_id}/check", response_model=Project)
async def manual_check(project_id: str, current_user: str = Depends(get_current_user)):
    existing = await db.projects.find_one({"id": project_id, "user_id": current_user})
    if not existing:
        raise HTTPException(status_code=404, detail="Projeto não encontrado")
    await check_project_status(project_id)
    doc = await db.projects.find_one({"id": project_id, "user_id": current_user}, {"_id": 0})
    return doc_to_project(doc)


@router.post("/check-all")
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
