import uuid
from types import SimpleNamespace

import pytest

from app.core.crypto import encrypt_text
from app.db.session import get_session_factory, init_db
from app.models import JournalEntry, User
from app.services.chat.orchestrator import PreparedTurn, PipelineTimings, _clean_reply, _history_turns, run_chat
from app.services.chat.router import EMOTIONAL_SUPPORT, route_intent, style_hint
from app.services.llm.provider import LLMResult, OllamaProvider


class RecordingLLM:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def generate(
        self,
        prompt: str,
        context: str = "",
        system: str = "",
        history: list[dict] | None = None,
        reply_language: str = "en",
        intent: str = "CASUAL",
    ) -> LLMResult:
        self.calls.append(
            {
                "prompt": prompt,
                "context": context,
                "system": system,
                "history": list(history or []),
                "reply_language": reply_language,
                "intent": intent,
            }
        )
        prior = " ".join(str(item.get("text") or "") for item in (history or []))
        blob = f"{prior} {prompt}".lower()
        if "biology" in blob and "not chemistry" in prompt.lower():
            text = "Got it — biology, not chemistry."
        elif "physics" in blob and "friday" in blob:
            text = "You were worried about the physics exam on Friday."
        else:
            text = "I hear you about that."
        return LLMResult(text=text, model="recording", fallback_used=False, ttft_ms=0, total_ms=0)

    def iter_generate(self, *args, **kwargs):
        yield self.generate(*args, **kwargs).text


async def _user(db, suffix: str) -> User:
    user = User(
        email=f"{suffix}-{uuid.uuid4().hex[:8]}@example.com",
        password_hash="test",
        preferred_language="en",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def test_emotional_support_style_hint_is_not_a_length_straitjacket():
    hint = style_hint(EMOTIONAL_SUPPORT, "en").lower()
    assert "one or two short sentences" not in hint
    assert "unless they asked" in hint


def test_indic_reply_instruction_is_not_a_length_straitjacket():
    from app.services.language.catalog import reply_instruction

    assert "one or two short sentences" not in reply_instruction("hi").lower()
    assert "one or two short sentences" not in reply_instruction("kn").lower()


def test_failed_parse_is_not_yeah():
    prepared = PreparedTurn(
        hub=SimpleNamespace(language="en", romanized=False),
        risk=SimpleNamespace(level="low"),
        conv=SimpleNamespace(id="c"),
        route=route_intent("I'm sad"),
        context="",
        hits=[],
        prior=[],
        suggested=[],
        timings=PipelineTimings(),
    )
    empty = _clean_reply("", prepared)
    leaked = _clean_reply("Okay, the user said hello. I need to greet them.", prepared)
    assert "yeah?" not in empty.lower()
    assert "yeah?" not in leaked.lower()
    assert "missed that" in empty.lower()


def test_build_messages_keeps_budgeted_history_beyond_six_turns():
    provider = OllamaProvider("http://127.0.0.1:11434", "qwen3:4b", "mistral:latest")
    history = [
        {"role": "user" if i % 2 == 0 else "assistant", "text": f"unique-{i} fact"}
        for i in range(12)
    ]
    messages = provider._build_messages("now", "", "sys", history)
    blob = " ".join(item["content"] for item in messages)
    assert "unique-0" in blob
    assert "unique-11" in blob


def test_history_budget_keeps_named_exam_fact():
    class Row:
        def __init__(self, role: str, text: str) -> None:
            self.role = role
            self.body_encrypted = encrypt_text(text)

    rows = [
        Row("user", "My physics exam is on Friday."),
        Row("assistant", "That Friday physics exam sounds heavy."),
    ]
    prior = _history_turns(rows)
    blob = " ".join(item["text"] for item in prior).lower()
    assert "physics" in blob
    assert "friday" in blob


@pytest.mark.asyncio
async def test_multi_turn_history_includes_prior_user_fact(monkeypatch):
    rec = RecordingLLM()
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "history")
        first = await run_chat(
            db,
            user.id,
            "My name is Arjun and I have a physics exam on Friday. I'm stressed about it.",
            None,
            None,
            "en",
        )
        await run_chat(
            db,
            user.id,
            "What was I worried about?",
            first.conversation_id,
            None,
            "en",
        )
    assert rec.calls, "LLM should have been called"
    blob = " ".join(
        str(item.get("text") or "") for item in rec.calls[-1]["history"]
    ).lower()
    assert "physics" in blob
    assert "friday" in blob


@pytest.mark.asyncio
async def test_correction_is_in_later_prompt(monkeypatch):
    rec = RecordingLLM()
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "fix")
        first = await run_chat(
            db, user.id, "I'm anxious about chemistry lab tomorrow.", None, None, "en"
        )
        second = await run_chat(
            db,
            user.id,
            "No, I meant biology, not chemistry.",
            first.conversation_id,
            None,
            "en",
        )
    assert "biology" in second.response.lower()
    blob = " ".join(str(item.get("text") or "") for item in rec.calls[-1]["history"]).lower()
    assert "chemistry" in blob


@pytest.mark.asyncio
async def test_journal_body_is_not_in_chat_prompt(monkeypatch):
    rec = RecordingLLM()
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    secret = "PURPLE-MANGO-TOKEN-9921"
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "journal")
        db.add(
            JournalEntry(
                user_id=user.id,
                title="private",
                body_encrypted=encrypt_text(f"{secret} I argued with my cousin about money."),
                mood=3,
            )
        )
        await db.commit()
        await run_chat(
            db,
            user.id,
            "I'm feeling sad today.",
            None,
            None,
            "en",
        )
    assert rec.calls
    blob = json_blob(rec.calls[-1])
    assert secret.lower() not in blob
    assert "cousin" not in blob


def json_blob(call: dict) -> str:
    parts = [call.get("prompt") or "", call.get("context") or "", call.get("system") or ""]
    parts.extend(str(item.get("text") or "") for item in call.get("history") or [])
    return " ".join(parts).lower()


@pytest.mark.asyncio
async def test_user_cannot_open_another_users_conversation(client):
    email_a = f"a-{uuid.uuid4().hex[:8]}@example.com"
    email_b = f"b-{uuid.uuid4().hex[:8]}@example.com"
    await client.post("/api/auth/signup", json={"email": email_a, "password": "password123"})
    chat = await client.post("/api/chat", json={"message": "My brother's name is Vikram"})
    conversation_id = chat.json()["conversation_id"]
    client.cookies.clear()
    await client.post("/api/auth/signup", json={"email": email_b, "password": "password123"})
    opened = await client.get(f"/api/conversations/{conversation_id}")
    assert opened.status_code == 404
    listed = await client.get("/api/conversations")
    assert conversation_id not in {item["id"] for item in listed.json()}
