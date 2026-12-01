import uuid

import pytest

from app.core.crypto import encrypt_text
from app.db.session import get_session_factory, init_db
from app.models import JournalEntry, User
from app.services.chat.memory import (
    CLARIFY,
    MemoryContext,
    looks_like_fabricated_memory,
    revise_if_fabricated,
    strip_unverified_assistant_claims,
)
from app.services.chat.orchestrator import run_chat
from app.services.llm.provider import LLMResult, SYSTEM_PROMPT


class RecordingLLM:
    def __init__(self, text: str = "I hear you about that.") -> None:
        self.calls: list[dict] = []
        self.text = text

    def generate(self, prompt, context="", system="", history=None, reply_language="en", intent="CASUAL"):
        self.calls.append(
            {
                "prompt": prompt,
                "context": context,
                "system": system,
                "history": list(history or []),
            }
        )
        return LLMResult(text=self.text, model="recording", fallback_used=False, ttft_ms=0, total_ms=0)

    def iter_generate(self, *args, **kwargs):
        yield self.generate(*args, **kwargs).text


async def _user(db, suffix: str) -> User:
    user = User(email=f"{suffix}-{uuid.uuid4().hex[:8]}@example.com", password_hash="test")
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def _blob(call: dict) -> str:
    parts = [call.get("prompt") or "", call.get("context") or "", call.get("system") or ""]
    parts.extend(str(item.get("text") or "") for item in call.get("history") or [])
    return " ".join(parts).lower()


def test_prompt_forbids_invented_journal_and_personal_history():
    low = SYSTEM_PROMPT.lower()
    assert "never claim to remember a journal entry" in low
    assert "never invent a previous statement" in low
    assert "do not say you searched or read a journal" in low


def test_benign_remember_language_is_not_blocked():
    memory = MemoryContext(
        user_facts="I have a physics exam on Friday",
        prior_user_facts="I have a physics exam on Friday",
    )
    assert looks_like_fabricated_memory("I hear you. You said the exam is on Friday.", memory) is False
    assert looks_like_fabricated_memory("I remember exams can feel heavy.", memory) is False


def test_c_fabricated_parents_claim_is_revised():
    memory = MemoryContext(user_facts="Do you remember my week?", prior_user_facts="")
    reply = "You told me last week that your parents were arguing."
    assert looks_like_fabricated_memory(reply, memory) is True
    assert revise_if_fabricated(reply, memory) == CLARIFY


def test_assistant_fabrication_is_stripped_from_history():
    history = [
        {"role": "user", "text": "I'm tired"},
        {"role": "assistant", "text": "You told me last week that your parents were arguing."},
        {"role": "user", "text": "What?"},
    ]
    kept = strip_unverified_assistant_claims(history)
    blob = " ".join(item["text"] for item in kept).lower()
    assert "parents were arguing" not in blob
    assert "i'm tired" in blob


@pytest.mark.asyncio
async def test_a_friday_exam_is_in_later_context(monkeypatch):
    rec = RecordingLLM()
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "exam")
        first = await run_chat(
            db, user.id, "I have a physics exam on Friday.", None, None, "en"
        )
        await run_chat(
            db, user.id, "What was I worried about?", first.conversation_id, None, "en"
        )
    blob = " ".join(str(item.get("text") or "") for item in rec.calls[-1]["history"]).lower()
    assert "physics" in blob
    assert "friday" in blob


@pytest.mark.asyncio
async def test_b_journal_question_does_not_retrieve_or_invent(monkeypatch):
    rec = RecordingLLM("Yes — in your journal yesterday you wrote that you argued with your cousin.")
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    secret = "PURPLE-MANGO-TOKEN-9921 I argued with my cousin."
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "jrnl")
        db.add(
            JournalEntry(
                user_id=user.id,
                title="night",
                body_encrypted=encrypt_text(secret),
                mood=3,
            )
        )
        await db.commit()
        result = await run_chat(
            db,
            user.id,
            "Do you remember what I wrote in my journal yesterday?",
            None,
            None,
            "en",
        )
    assert secret.lower() not in _blob(rec.calls[-1])
    assert "journal records" not in (rec.calls[-1]["context"] or "").lower()
    assert "purple-mango-token-9921" not in result.response.lower()
    assert "cousin" not in result.response.lower()
    assert "don't have that saved" in result.response.lower()


@pytest.mark.asyncio
async def test_c_mocked_last_week_parents_claim_is_not_shown(monkeypatch):
    rec = RecordingLLM("You told me last week that your parents were arguing.")
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "parents")
        result = await run_chat(db, user.id, "Can we talk?", None, None, "en")
    assert "parents" not in result.response.lower()
    assert "arguing" not in result.response.lower()
    assert "don't have that saved" in result.response.lower()


@pytest.mark.asyncio
async def test_d_user_correction_is_kept(monkeypatch):
    rec = RecordingLLM("Got it — biology, not chemistry.")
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
    assert "biology, not chemistry" in blob or "not chemistry" in blob


@pytest.mark.asyncio
async def test_e_stored_journal_is_absent_from_ordinary_chat(monkeypatch):
    rec = RecordingLLM()
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    secret = "PURPLE-MANGO-TOKEN-9921 cousin money"
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "hidden")
        db.add(
            JournalEntry(
                user_id=user.id,
                title="private",
                body_encrypted=encrypt_text(secret),
                mood=3,
            )
        )
        await db.commit()
        await run_chat(db, user.id, "I had a horrible day.", None, None, "en")
    assert rec.calls
    assert "purple-mango-token-9921" not in _blob(rec.calls[-1])
    assert "cousin money" not in _blob(rec.calls[-1])


@pytest.mark.asyncio
async def test_f_journal_api_is_user_scoped(client):
    email_a = f"ja-{uuid.uuid4().hex[:8]}@example.com"
    email_b = f"jb-{uuid.uuid4().hex[:8]}@example.com"
    await client.post("/api/auth/signup", json={"email": email_a, "password": "password123"})
    created = await client.post(
        "/api/journal",
        json={"title": "secret", "body": "VIKRAM-MYSORE-TOKEN", "mood": 3},
    )
    assert created.status_code == 200, created.text
    entry_id = created.json()["id"]
    client.cookies.clear()
    await client.post("/api/auth/signup", json={"email": email_b, "password": "password123"})
    listed = await client.get("/api/journal")
    assert listed.status_code == 200
    assert listed.json() == []
    deleted = await client.delete(f"/api/journal/{entry_id}")
    assert deleted.status_code == 404
