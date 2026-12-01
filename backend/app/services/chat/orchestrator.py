from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import decrypt_text, encrypt_text
from app.db.session import retry_if_locked
from app.models import Conversation, Message, RiskAssessment
from app.schemas import ChatResponse, SourceOut
from app.services.chat.memory import (
    MemoryContext,
    build_memory_context,
    invented_helpline,
    journal_requested,
    revise_if_fabricated,
    strip_unverified_assistant_claims,
)
from app.services.chat.policy import policy_hint, response_policy, revise_if_off_policy
from app.services.chat.router import (
    CASUAL,
    CRISIS,
    GOODBYE,
    GREETING,
    KNOWLEDGE_INTENTS,
    RESOURCE_SEARCH,
    Route,
    needs_llm,
    quick_reply,
    route_intent,
)
from app.services.language import LanguagePipeline
from app.services.language.catalog import is_supported
from app.services.language.register import keep_or_repair, looks_like_register_miss
from app.services.llm import (
    SYSTEM_PROMPT,
    get_llm_provider,
    looks_like_lecture,
    looks_like_reasoning,
    parse_final_response,
)
from app.services.rag import Retriever
from app.services.rag.retriever import Retrieved
from app.services.safety import SafetyProvider

log = logging.getLogger("sahaya.chat")

_pipeline: LanguagePipeline | None = None
_safety: SafetyProvider | None = None
_retriever: Retriever | None = None


def language_pipeline() -> LanguagePipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = LanguagePipeline()
    return _pipeline


def safety() -> SafetyProvider:
    global _safety
    if _safety is None:
        _safety = SafetyProvider()
    return _safety


def retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
        inner = getattr(_retriever.store, "inner", None)
        if inner is None or not inner.metas:
            from app.services.rag.seed import load_seed_into

            load_seed_into(_retriever)
    return _retriever


@dataclass
class PipelineTimings:
    language_ms: int = 0
    safety_ms: int = 0
    intent_ms: int = 0
    rag_ms: int = 0
    prompt_ms: int = 0
    llm_ms: int = 0
    ttft_ms: int | None = None
    parse_ms: int = 0
    safety_validate_ms: int = 0
    restore_ms: int = 0
    total_ms: int = 0
    llm_calls: int = 0

    eval_count: int | None = None
    tok_s: float | None = None
    intent: str = ""
    emotion: str = ""
    rag_used: int = 0
    rag_hits: int = 0

    def as_dict(self) -> dict:
        return {
            "language_ms": self.language_ms,
            "safety_ms": self.safety_ms,
            "intent_ms": self.intent_ms,
            "rag_ms": self.rag_ms,
            "prompt_ms": self.prompt_ms,
            "llm_ms": self.llm_ms,
            "ttft_ms": self.ttft_ms,
            "parse_ms": self.parse_ms,
            "safety_validate_ms": self.safety_validate_ms,
            "restore_ms": self.restore_ms,
            "total_ms": self.total_ms,
            "llm_calls": self.llm_calls,
            "eval_count": self.eval_count,
            "tok_s": self.tok_s,
            "intent": self.intent,
            "emotion": self.emotion,
            "rag_used": self.rag_used,
            "rag_hits": self.rag_hits,
        }


@dataclass
class PreparedTurn:
    hub: object
    risk: object
    conv: Conversation
    route: Route
    context: str
    hits: list
    prior: list[dict]
    suggested: list[str]
    timings: PipelineTimings
    user_text: str = ""
    crisis_reply: str | None = None
    started: float = 0.0
    memory: MemoryContext | None = None
    policy: str = "listen"


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _filter_hits(hits: list, min_score: float, top_k: int) -> list:
    kept = [h for h in hits if getattr(h, "score", 0) >= min_score]
    kept.sort(key=lambda h: getattr(h, "score", 0), reverse=True)
    return kept[:top_k]


def _source_out(hits: list) -> list[SourceOut]:
    out = []
    for hit in hits:
        out.append(
            SourceOut(
                title=hit.title,
                source=hit.source,
                url=hit.url or "",
                retrieved_at=hit.retrieved_at,
                trust_level=hit.trust_level,
                is_live=hit.is_live,
            )
        )
    return out


def _history_turns(rows: list) -> list[dict]:
    prior: list[dict] = []
    for item in rows:
        text = decrypt_text(item.body_encrypted)
        if item.role == "assistant":
            text = parse_final_response(text)
            if not text or looks_like_reasoning(text) or looks_like_lecture(text):
                continue
        prior.append({"role": item.role, "text": text})
    budget = max(800, int(get_settings().max_context_tokens * 2))
    kept: list[dict] = []
    used = 0
    for turn in reversed(prior):
        n = len(str(turn.get("text") or ""))
        if kept and used + n > budget:
            break
        kept.append(turn)
        used += n
        if len(kept) >= 12:
            break
    kept.reverse()
    return kept


def _chat_system(hub, route: Route, memory: MemoryContext | None = None, policy: str = "listen") -> str:
    from app.services.language.catalog import reply_instruction

    outbound = _outbound_hub(hub)
    lang_line = reply_instruction(outbound.language, getattr(outbound, "romanized", False))
    system = SYSTEM_PROMPT.strip()
    if lang_line:
        system = f"{lang_line}\n{system}"
    if memory is not None:
        system = f"{system}\n{memory.system_note()}"
    extra = policy_hint(policy, outbound.language, getattr(outbound, "romanized", False))
    if extra:
        system = f"{system}\n{extra}"
    return system


def _resource_facts() -> str:
    items = []
    for item in safety().resources.get("resources", [])[:5]:
        phones = ", ".join(item.get("phones", []))
        items.append(f"{item.get('name')}: {phones}")
    verified = safety().resources.get("last_verified") or ""
    stamp = f" Verified {verified}." if verified else ""
    return "Official Indian helplines:" + stamp + "\n" + "\n".join(items)


def _resource_hits() -> list:
    data = safety().resources
    verified = data.get("last_verified")
    hits = []
    for item in data.get("resources", [])[:5]:
        phones = ", ".join(item.get("phones", []))
        hits.append(
            Retrieved(
                text=f"{item.get('name')}: {phones}",
                title=str(item.get("name") or "Helpline"),
                source=str(item.get("source") or "official listing"),
                url=str(item.get("url") or ""),
                retrieved_at=verified,
                trust_level=str(item.get("trust_level") or "official"),
                is_live=False,
                score=1.0,
            )
        )
    return hits


def _uses_english_hub_input(hub) -> bool:
    settings = get_settings()
    if settings.generation_path == "translation_assisted" and getattr(hub, "language", "en") != "en":
        english = str(getattr(hub, "english_text", "") or "").strip()
        original = str(getattr(hub, "original_text", "") or "").strip()
        return bool(english and english != original)
    return False


def _llm_user_text(prepared: PreparedTurn) -> str:
    if _uses_english_hub_input(prepared.hub):
        return str(getattr(prepared.hub, "english_text", "") or "").strip() or prepared.user_text
    return prepared.user_text


def _stream_live(hub) -> bool:
    settings = get_settings()
    if settings.generation_path == "translation_assisted" and getattr(hub, "language", "en") != "en":
        english = (getattr(hub, "english_text", "") or "").strip()
        original = (getattr(hub, "original_text", "") or getattr(hub, "native_text", "") or "").strip()
        if english and english != original:
            return False
    return not _will_restore(hub)


def _reply_language(hub, selected: str) -> str:
    detected = getattr(hub, "language", "en") or "en"
    if detected != "en":
        return detected
    if selected and selected != "en" and is_supported(selected):
        return selected
    return "en"


def _will_restore(hub) -> bool:
    lang = getattr(hub, "reply_language", None) or getattr(hub, "language", "en") or "en"
    return lang != "en"


def _outbound_hub(hub):
    lang = getattr(hub, "reply_language", None) or getattr(hub, "language", "en") or "en"
    if lang == getattr(hub, "language", "en") and not _will_restore(hub):
        return hub
    return SimpleNamespace(
        language=lang,
        romanized=False,
        original_text=getattr(hub, "original_text", ""),
        native_text=getattr(hub, "native_text", ""),
        english_text=getattr(hub, "english_text", ""),
    )


def _apply_register(text: str, prepared: PreparedTurn) -> str:
    return keep_or_repair(text or "", _outbound_hub(prepared.hub), prepared.policy)


def _clean_reply(text: str, prepared: PreparedTurn, *, check_register: bool = True) -> str:
    reply = parse_final_response(text, first_turn=not prepared.prior)
    if not reply or looks_like_reasoning(reply) or looks_like_lecture(reply):
        if check_register and looks_like_register_miss(reply or "", prepared.hub):
            return keep_or_repair(reply or "", prepared.hub, prepared.policy)
        return "I missed that. Can you say it again in a different way?"
    if check_register:
        return _apply_register(reply, prepared)
    return reply


async def _prepare_turn(
    db: AsyncSession,
    user_id: str,
    message: str,
    conversation_id: str | None,
    language_override: str | None,
    preferred_language: str,
) -> PreparedTurn:
    settings = get_settings()
    timings = PipelineTimings()
    started = time.perf_counter()
    lang = language_pipeline()
    safe = safety()

    target = language_override or preferred_language or "en"
    if not is_supported(target):
        target = "en"

    t0 = time.perf_counter()
    hub = await asyncio.to_thread(lang.to_english_hub, message, target)
    hub.reply_language = _reply_language(hub, target)
    timings.language_ms = _ms(t0)

    t0 = time.perf_counter()
    risk = await asyncio.to_thread(safe.classify, message, hub.english_text)
    timings.safety_ms = _ms(t0)

    t0 = time.perf_counter()
    route = route_intent(hub.english_text, risk.level)
    timings.intent_ms = _ms(t0)
    timings.intent = route.intent
    timings.emotion = route.emotion

    conv = None
    if conversation_id:
        conv = await db.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.deleted_at.is_(None),
            )
        )
    if conv is None:
        conv = Conversation(user_id=user_id, title=message[:80])
        db.add(conv)
        await retry_if_locked(db.flush)

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        body_encrypted=encrypt_text(message),
        language=hub.language,
        risk_level=risk.level,
    )
    db.add(user_msg)
    await retry_if_locked(db.flush)
    db.add(
        RiskAssessment(
            message_id=user_msg.id,
            level=risk.level,
            method=risk.method,
            confidence=risk.confidence,
        )
    )

    suggested: list[str] = []
    if route.intent not in {GREETING, CASUAL, GOODBYE} or risk.level in {"high", "crisis"}:
        suggested = safe.suggested_tools(risk.level, hub.english_text)
    hits: list = []
    context = ""
    crisis_reply = None

    if risk.level == "crisis":
        crisis_reply = safe.crisis_reply(hub.reply_language or hub.language)
        route = Route(CRISIS, False, "crisis_safety", route.emotion)
    elif route.intent == RESOURCE_SEARCH:
        hits = _resource_hits()
        context = _resource_facts()
        timings.rag_used = 0
        timings.rag_hits = 0
    elif route.use_rag:
        t0 = time.perf_counter()
        try:
            rag = await asyncio.to_thread(retriever)
            raw = await asyncio.to_thread(rag.search, hub.english_text, settings.rag_top_k)
            hits = _filter_hits(raw, settings.rag_min_score, settings.rag_top_k)
            context = rag.context_block(hits) if hits else ""
        except Exception:
            hits = []
            context = ""
        timings.rag_ms = _ms(t0)
        timings.rag_used = 1 if hits else 0
        timings.rag_hits = len(hits)

    prior: list[dict] = []
    skip_history = bool(crisis_reply) or not needs_llm(route)
    if not skip_history:
        history = await db.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at.asc(), Message.id.asc())
        )
        prior = strip_unverified_assistant_claims(
            _history_turns([row for row in list(history) if row.id != user_msg.id][-24:])
        )

    requested = journal_requested(message)
    memory = build_memory_context(prior, message, [], context, requested)
    policy = response_policy(message, route, prior)
    context = memory.context_block()

    return PreparedTurn(
        hub=hub,
        risk=risk,
        conv=conv,
        route=route,
        context=context,
        hits=hits,
        prior=prior,
        suggested=suggested,
        timings=timings,
        user_text=message,
        crisis_reply=crisis_reply,
        started=started,
        memory=memory,
        policy=policy,
    )


def _finish_response(
    reply: str,
    prepared: PreparedTurn,
    include_sources: bool,
) -> ChatResponse:
    settings = get_settings()
    prepared.timings.total_ms = _ms(prepared.started)
    log.info(
        "pipeline intent=%s risk=%s rag_hits=%s llm_calls=%s ttft_ms=%s llm_ms=%s tok_s=%s total_ms=%s",
        prepared.route.intent,
        prepared.risk.level,
        len(prepared.hits),
        prepared.timings.llm_calls,
        prepared.timings.ttft_ms,
        prepared.timings.llm_ms,
        prepared.timings.tok_s,
        prepared.timings.total_ms,
    )
    payload = ChatResponse(
        response=reply,
        language=getattr(prepared.hub, "reply_language", None) or prepared.hub.language,
        risk_level=prepared.risk.level,
        confidence=prepared.risk.confidence,
        conversation_id=prepared.conv.id,
        sources=_source_out(prepared.hits) if include_sources else [],
        suggested_tools=prepared.suggested,
    )
    if settings.debug_pipeline:
        payload.timings = prepared.timings.as_dict()
        payload.timings["language"] = getattr(prepared.hub, "reply_language", None) or prepared.hub.language
        payload.timings["risk"] = prepared.risk.level
        payload.timings["model"] = settings.llm_model
        payload.timings["policy"] = prepared.policy
        payload.timings["xlit_path"] = getattr(prepared.hub, "xlit_path", None)
        payload.timings["generation_path"] = settings.generation_path
        payload.timings["llm_input"] = "english_hub" if _uses_english_hub_input(prepared.hub) else "original"
        payload.timings["english_hub_differs"] = int(
            str(getattr(prepared.hub, "english_text", "") or "")
            != str(getattr(prepared.hub, "original_text", "") or prepared.user_text)
        )
        payload.timings["transliterated"] = int(bool(getattr(prepared.hub, "transliterated_text", None)))
        payload.timings["journal_retrieved"] = int(bool(prepared.memory and prepared.memory.journal_records))
    return payload


async def _persist_assistant(db: AsyncSession, prepared: PreparedTurn, reply: str) -> None:
    assistant = Message(
        conversation_id=prepared.conv.id,
        role="assistant",
        body_encrypted=encrypt_text(reply),
        language=getattr(prepared.hub, "reply_language", None) or prepared.hub.language,
        risk_level=prepared.risk.level,
    )
    db.add(assistant)
    await retry_if_locked(db.commit)


async def run_chat(
    db: AsyncSession,
    user_id: str,
    message: str,
    conversation_id: str | None,
    language_override: str | None,
    preferred_language: str,
) -> ChatResponse:
    prepared = await _prepare_turn(
        db, user_id, message, conversation_id, language_override, preferred_language
    )
    lang = language_pipeline()
    safe = safety()
    llm = get_llm_provider()
    include_sources = prepared.route.intent in KNOWLEDGE_INTENTS and bool(prepared.hits)

    if prepared.crisis_reply:
        reply = prepared.crisis_reply
        await _persist_assistant(db, prepared, reply)
        return _finish_response(reply, prepared, False)

    outbound = _outbound_hub(prepared.hub)
    quick = quick_reply(
        prepared.route,
        outbound.language,
        getattr(outbound, "romanized", False),
    )
    if quick and not needs_llm(prepared.route):
        prepared.timings.llm_calls = 0
        prepared.timings.ttft_ms = 0
        await _persist_assistant(db, prepared, quick)
        return _finish_response(quick, prepared, False)

    t0 = time.perf_counter()
    system = _chat_system(prepared.hub, prepared.route, prepared.memory, prepared.policy)
    prepared.timings.prompt_ms = _ms(t0)
    t0 = time.perf_counter()
    llm_text = _llm_user_text(prepared)
    result = await asyncio.to_thread(
        llm.generate,
        llm_text,
        prepared.context,
        system,
        prepared.prior,
        outbound.language,
        prepared.route.intent,
    )
    prepared.timings.llm_ms = _ms(t0)
    prepared.timings.llm_calls = 0 if result.fallback_used else 1
    prepared.timings.ttft_ms = result.ttft_ms
    prepared.timings.eval_count = result.eval_count
    if result.eval_count and result.total_ms:
        prepared.timings.tok_s = round(result.eval_count / max(result.total_ms / 1000, 0.001), 2)

    t0 = time.perf_counter()
    live = _stream_live(prepared.hub)
    draft = _clean_reply(result.text, prepared, check_register=live)
    if prepared.memory is not None:
        draft = revise_if_fabricated(draft, prepared.memory)
    draft = revise_if_off_policy(draft, prepared.policy)
    prepared.timings.parse_ms = _ms(t0)

    t0 = time.perf_counter()
    ok, _reason = safe.validate_response(draft, False)
    if ok and invented_helpline(draft):
        ok, _reason = False, "helpline"
    prepared.timings.safety_validate_ms = _ms(t0)
    if not ok:
        draft = safe.fallback_reply()

    t0 = time.perf_counter()
    if live:
        reply = draft
    else:
        reply = await asyncio.to_thread(lang.restore, draft, _outbound_hub(prepared.hub))
        reply = _apply_register(reply, prepared)
    prepared.timings.restore_ms = _ms(t0)

    await _persist_assistant(db, prepared, reply)
    return _finish_response(reply, prepared, include_sources)


async def stream_chat(
    db: AsyncSession,
    user_id: str,
    message: str,
    conversation_id: str | None,
    language_override: str | None,
    preferred_language: str,
) -> AsyncIterator[dict]:
    prepared = await _prepare_turn(
        db, user_id, message, conversation_id, language_override, preferred_language
    )
    lang = language_pipeline()
    safe = safety()
    llm = get_llm_provider()
    include_sources = prepared.route.intent in KNOWLEDGE_INTENTS and bool(prepared.hits)

    if prepared.crisis_reply:
        yield {"type": "token", "text": prepared.crisis_reply}
        await _persist_assistant(db, prepared, prepared.crisis_reply)
        done = _finish_response(prepared.crisis_reply, prepared, False)
        yield {"type": "done", **done.model_dump()}
        return

    outbound = _outbound_hub(prepared.hub)
    quick = quick_reply(
        prepared.route,
        outbound.language,
        getattr(outbound, "romanized", False),
    )
    if quick and not needs_llm(prepared.route):
        prepared.timings.llm_calls = 0
        prepared.timings.ttft_ms = 0
        yield {"type": "token", "text": quick}
        await _persist_assistant(db, prepared, quick)
        done = _finish_response(quick, prepared, False)
        yield {"type": "done", **done.model_dump()}
        return

    queue: asyncio.Queue[str | None] = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def produce() -> None:
        try:
            for piece in llm.iter_generate(
                _llm_user_text(prepared),
                prepared.context,
                _chat_system(prepared.hub, prepared.route, prepared.memory, prepared.policy),
                prepared.prior,
                outbound.language,
                prepared.route.intent,
            ):
                loop.call_soon_threadsafe(queue.put_nowait, piece)
        except Exception as exc:
            log.warning("stream produce failed: %s", exc)
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    t0 = time.perf_counter()
    worker = asyncio.create_task(asyncio.to_thread(produce))
    raw_parts: list[str] = []
    first = True
    while True:
        piece = await queue.get()
        if piece is None:
            break
        raw_parts.append(piece)
        if first:
            prepared.timings.ttft_ms = _ms(t0)
            first = False
        if _stream_live(prepared.hub):
            yield {"type": "token", "text": piece}
    await worker
    prepared.timings.llm_ms = _ms(t0)
    prepared.timings.llm_calls = 1
    if getattr(llm, "_last_stats", None) is not None:
        stats = llm._last_stats
        if getattr(stats, "ttft_ms", None) is not None:
            prepared.timings.ttft_ms = stats.ttft_ms
        if getattr(stats, "eval_count", None) is not None:
            prepared.timings.eval_count = stats.eval_count
            if stats.eval_count and stats.total_ms:
                prepared.timings.tok_s = round(stats.eval_count / max(stats.total_ms / 1000, 0.001), 2)

    t0 = time.perf_counter()
    live = _stream_live(prepared.hub)
    draft = _clean_reply("".join(raw_parts), prepared, check_register=live)
    if prepared.memory is not None:
        draft = revise_if_fabricated(draft, prepared.memory)
    draft = revise_if_off_policy(draft, prepared.policy)
    prepared.timings.parse_ms = _ms(t0)
    t0 = time.perf_counter()
    ok, _reason = safe.validate_response(draft, False)
    if ok and invented_helpline(draft):
        ok, _reason = False, "helpline"
    prepared.timings.safety_validate_ms = _ms(t0)
    if not ok:
        draft = safe.fallback_reply()
    raw_joined = "".join(raw_parts).strip()
    if live and draft.strip() != raw_joined:
        yield {"type": "replace", "text": draft}

    t0 = time.perf_counter()
    if live:
        reply = draft
    else:
        reply = await asyncio.to_thread(lang.restore, draft, _outbound_hub(prepared.hub))
        reply = _apply_register(reply, prepared)
    prepared.timings.restore_ms = _ms(t0)
    if not live:
        yield {"type": "token", "text": reply}

    await _persist_assistant(db, prepared, reply)
    done = _finish_response(reply, prepared, include_sources)
    yield {"type": "done", **done.model_dump()}
