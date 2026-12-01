from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.crypto import decrypt_text, encrypt_text
from backend.database.models import Conversation, Message, RiskAssessment, User
from backend.database.session import new_uuid
from backend.services.language.pipeline import process_user_text, restore_response
from backend.services.llm import get_llm_provider
from backend.services.llm.base import LLMRequest
from backend.services.llm.template import TemplateLLMProvider
from backend.services.rag.indexer import format_retrieved, hits_to_sources, retrieve
from backend.services.safety.hybrid import HybridSafetyProvider, fallback_safe_message

DISCLAIMER = (
    "Sahaya is an AI support and information assistant, not a substitute for "
    "qualified mental-health professionals or emergency services."
)


@dataclass
class PipelineResult:
    response: str
    language: str
    risk_level: str
    confidence: float
    sources: list[dict]
    suggested_tools: list[str]
    live_data: bool
    conversation_id: str
    message_id: str
    disclaimer: str = DISCLAIMER


def suggest_tools(english: str, risk: str) -> list[str]:
    text = english.lower()
    tools: list[str] = []
    if any(w in text for w in ("stress", "panic", "anxi", "heart", "breath")):
        tools.append("breathing")
    if any(w in text for w in ("overwhel", "panic", "dissoc", "here")):
        tools.append("grounding")
    if any(w in text for w in ("sleep", "insomnia", "tired")):
        tools.append("sleep")
    if "exam" in text or "college" in text or "work" in text:
        tools.append("journal")
    if risk in {"moderate", "high"}:
        tools.extend(["mood", "journal"])
    seen: list[str] = []
    for item in tools:
        if item not in seen:
            seen.append(item)
    return seen[:4]


async def run_chat(
    db: AsyncSession,
    user: User,
    message: str,
    conversation_id: str | None,
    language_override: str | None,
) -> PipelineResult:
    lang = process_user_text(message, language_override)
    safety = HybridSafetyProvider()
    risk = safety.classify(lang.original, lang.english_text)

    if conversation_id:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user.id,
                Conversation.deleted_at.is_(None),
            )
        )
        conversation = result.scalar_one_or_none()
    else:
        conversation = None
    if conversation is None:
        conversation = Conversation(
            id=new_uuid(),
            user_id=user.id,
            title=message[:80],
        )
        db.add(conversation)
        await db.flush()

    user_msg = Message(
        id=new_uuid(),
        conversation_id=conversation.id,
        role="user",
        body_encrypted=encrypt_text(message),
        language=lang.language,
        risk_level=risk.level,
    )
    db.add(user_msg)
    db.add(
        RiskAssessment(
            id=new_uuid(),
            message_id=user_msg.id,
            level=risk.level,
            confidence=risk.confidence,
            method=risk.method,
        )
    )

    sources: list[dict] = []
    live_data = False
    if risk.level == "crisis":
        english_reply = safety.crisis_message(lang.language if lang.language in {"en", "hi"} else "en")
        for resource in safety.crisis_resources():
            sources.append(
                {
                    "title": resource.get("name", "Helpline"),
                    "source": resource.get("source", "verified registry"),
                    "url": resource.get("url"),
                    "retrieved_at": None,
                    "trust_level": resource.get("trust_level"),
                }
            )
        reply = english_reply if lang.language in {"en", "hi"} else restore_response(english_reply, lang)
        tools = ["breathing"]
    else:
        hits = retrieve(lang.english_text)
        sources = hits_to_sources(hits)
        live_data = any(h[0].retrieved_at for h in hits)
        retrieved = format_retrieved(hits)
        history_rows = await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.desc())
            .limit(8)
        )
        history: list[dict[str, str]] = []
        if user.long_term_memory_opt_in:
            for row in reversed(list(history_rows.scalars())):
                history.append({"role": row.role, "content": decrypt_text(row.body_encrypted)[:500]})
        llm = get_llm_provider()
        request = LLMRequest(
            user_english=lang.english_text,
            retrieved=retrieved,
            risk_level=risk.level,
            history=history,
        )
        generated = llm.generate(request)
        if not generated:
            generated = TemplateLLMProvider().generate(request)
        ok, _reason = safety.validate_response(generated, [h[0].text for h in hits])
        if not ok:
            generated = fallback_safe_message()
        reply = restore_response(generated, lang)
        tools = suggest_tools(lang.english_text, risk.level)

    assistant_msg = Message(
        id=new_uuid(),
        conversation_id=conversation.id,
        role="assistant",
        body_encrypted=encrypt_text(reply),
        language=lang.language,
        risk_level=risk.level,
    )
    db.add(assistant_msg)
    await db.commit()
    return PipelineResult(
        response=reply,
        language=lang.language,
        risk_level=risk.level,
        confidence=risk.confidence,
        sources=sources,
        suggested_tools=tools,
        live_data=live_data,
        conversation_id=conversation.id,
        message_id=assistant_msg.id,
    )
