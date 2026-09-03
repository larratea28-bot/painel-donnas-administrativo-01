"""AI Assistant endpoints (Gemini 3.1 Pro via Emergent Universal Key)."""
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends

from core import db, logger, get_current_user, EMERGENT_LLM_KEY
from models import AiChatRequest
from date_utils import br_today, days_to

router = APIRouter(prefix="/ai", tags=["ai"])


def build_concursos_context(docs: list) -> str:
    """Compact concursos snapshot for the AI system prompt."""
    if not docs:
        return "(usuário ainda não cadastrou nenhum concurso)"
    lines = []
    today = br_today()
    for c in docs:
        days = days_to(c.get("deadline", ""))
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


@router.post("/chat")
async def ai_chat(body: AiChatRequest, current_user: str = Depends(get_current_user)):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(status_code=500, detail="EMERGENT_LLM_KEY não configurada")
    if not body.message or not body.message.strip():
        raise HTTPException(status_code=400, detail="Mensagem vazia")

    # Load user's concursos as context
    docs = await db.concursos.find({"user_id": current_user}, {"_id": 0}).sort("deadline", 1).to_list(1000)
    context = build_concursos_context(docs)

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


@router.get("/history")
async def ai_history(session_id: str, current_user: str = Depends(get_current_user)):
    doc = await db.ai_chats.find_one({"session_id": session_id, "user_id": current_user}, {"_id": 0})
    return {"messages": (doc or {}).get("messages", [])}


@router.delete("/history")
async def ai_history_clear(session_id: str, current_user: str = Depends(get_current_user)):
    await db.ai_chats.delete_one({"session_id": session_id, "user_id": current_user})
    return {"ok": True}
