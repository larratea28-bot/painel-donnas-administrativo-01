"""Telegram service: per-user settings storage + notification senders."""
from datetime import datetime
import aiohttp

from core import db, decrypt_str, logger


def telegram_doc_id(user_id: str) -> str:
    return f"telegram:{user_id}"


async def get_telegram_settings_doc(user_id: str) -> dict:
    doc = await db.settings.find_one({"_id": telegram_doc_id(user_id)})
    return doc or {}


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
