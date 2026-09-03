"""Telegram settings endpoints (per-user)."""
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends

from core import encrypt_str, decrypt_str, get_current_user, db
from models import TelegramSettings, TelegramUpdate, TelegramTestRequest
from telegram_service import (
    telegram_doc_id,
    get_telegram_settings_doc,
    send_telegram_message,
)

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/telegram", response_model=TelegramSettings)
async def get_telegram_settings(current_user: str = Depends(get_current_user)):
    doc = await get_telegram_settings_doc(current_user)
    return TelegramSettings(
        enabled=doc.get("enabled", False),
        bot_token=decrypt_str(doc.get("bot_token_enc")),  # devolve o token decifrado pro próprio dono
        chat_id=doc.get("chat_id"),
        has_token=bool(doc.get("bot_token_enc")),
    )


@router.put("/telegram", response_model=TelegramSettings)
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


@router.post("/telegram/test")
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
