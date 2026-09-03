"""Concursos endpoints + reminder background loop."""
import asyncio
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException, Depends

from core import db, logger, get_current_user, CONCURSO_DAYS_THRESHOLD, CONCURSO_CHECK_INTERVAL
from models import Concurso, ConcursoCreate, ConcursoUpdate, BulkDeleteRequest
from date_utils import br_today, days_to
from telegram_service import notify_concurso_reminder

router = APIRouter(prefix="/concursos", tags=["concursos"])


def doc_to_concurso(doc: dict) -> Concurso:
    days = days_to(doc.get("deadline", ""))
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


@router.get("", response_model=List[Concurso])
async def list_concursos(current_user: str = Depends(get_current_user)):
    docs = await db.concursos.find({"user_id": current_user}, {"_id": 0}).sort("deadline", 1).to_list(1000)
    return [doc_to_concurso(d) for d in docs]


@router.post("", response_model=Concurso)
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
    return doc_to_concurso(doc)


@router.put("/{cid}", response_model=Concurso)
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
    return doc_to_concurso(doc)


@router.delete("/{cid}")
async def delete_concurso(cid: str, current_user: str = Depends(get_current_user)):
    res = await db.concursos.delete_one({"id": cid, "user_id": current_user})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Concurso não encontrado")
    return {"ok": True}


@router.post("/bulk-delete")
async def bulk_delete_concursos(body: BulkDeleteRequest, current_user: str = Depends(get_current_user)):
    if not body.ids:
        return {"deleted": 0}
    res = await db.concursos.delete_many({"id": {"$in": body.ids}, "user_id": current_user})
    return {"deleted": res.deleted_count}


# ---------- Reminder loop ----------
async def run_concursos_reminder_cycle():
    """For each concurso with <= CONCURSO_DAYS_THRESHOLD remaining and not yet expired,
    fire a Telegram reminder once per day."""
    today = br_today()
    today_iso = today.isoformat()
    cursor = db.concursos.find({}, {"_id": 0})
    async for c in cursor:
        days = days_to(c.get("deadline", ""))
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
