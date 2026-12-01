import uuid
from types import SimpleNamespace

import pytest

from app.db.session import get_session_factory, init_db
from app.models import User
from app.services.chat.orchestrator import _clean_reply, run_chat
from app.services.language.pipeline import in_target_script
from app.services.language.register import keep_or_repair, looks_like_register_miss, register_repair
from app.services.llm.provider import LLMResult


def _hub(**kwargs):
    data = {
        "language": "en",
        "english_text": "",
        "original_text": "",
        "native_text": "",
        "romanized": False,
    }
    data.update(kwargs)
    return SimpleNamespace(**data)


def test_native_hindi_latin_reply_is_a_miss():
    hub = _hub(language="hi", romanized=False, original_text="मुझे तनाव है")
    assert looks_like_register_miss("What is going on with you today?", hub) is True
    repair = register_repair(hub)
    assert in_target_script(repair, "hi")


def test_native_kannada_english_reply_is_a_miss():
    hub = _hub(language="kn", romanized=False, original_text="ನನಗೆ ಒತ್ತಡ")
    assert looks_like_register_miss("I understand you feel pressure.", hub) is True
    assert in_target_script(register_repair(hub), "kn")


def test_good_hindi_reply_is_kept():
    hub = _hub(language="hi", romanized=False)
    reply = "परीक्षा की वजह से तनाव होना आम है। क्या हुआ बताना चाहेंगे?"
    assert looks_like_register_miss(reply, hub) is False


def test_glued_latin_in_native_hindi_is_a_miss():
    hub = _hub(language="hi", romanized=False)
    assert looks_like_register_miss("क्या आप क्या संभaal कर रहे हैं?", hub) is True
    assert looks_like_register_miss("आपको अधिक शांति पाने के लिए मujhe baat karna hai?", hub) is True
    kept = "परीक्षा की वजह से college में तनाव हो सकता है।"
    assert looks_like_register_miss(kept, hub) is False
    split = keep_or_repair("शिक्षा छोड़ना असंभव नहीं है, लेकिन बातेin और बताओ?", hub)
    assert "बाते in" in split or "बाते" in split
    assert split != "क्या हुआ?"
    assert in_target_script(split, "hi")


def test_glued_latin_in_native_kannada_is_a_miss():
    hub = _hub(language="kn", romanized=False)
    assert looks_like_register_miss("ಯೇuve, ನಿಂತಿ ಸ್ವಸ್ತ ಮಾನವ", hub) is True
    kept = "ನನಗೆ ತುಂಬಾ ಒತ್ತಡವಾಗುತ್ತಿದೆ. exam ಬಗ್ಗೆ ಹೇಳಿ."
    assert looks_like_register_miss(kept, hub) is False


def test_romanized_thin_english_greeting_is_a_miss():
    hub = _hub(language="hi", romanized=True, original_text="Mujhe bahut pareshan ho raha hai")
    assert looks_like_register_miss("Hey there!", hub) is True
    repair = register_repair(hub)
    assert repair.startswith("Samajh")
    assert looks_like_register_miss("College ki wajah se pareshan hona mushkil hota hai. Aur kya chal raha hai?", hub) is False


def test_english_thin_greeting_is_not_treated_as_indic_miss():
    hub = _hub(language="en", romanized=False)
    assert looks_like_register_miss("Hey there!", hub) is False


class RecordingLLM:
    def __init__(self, text: str) -> None:
        self.text = text
        self.calls = []

    def generate(self, prompt, context="", system="", history=None, reply_language="en", intent="CASUAL"):
        self.calls.append({"prompt": prompt, "system": system})
        return LLMResult(text=self.text, model="recording", fallback_used=False, ttft_ms=0, total_ms=0)

    def iter_generate(self, *args, **kwargs):
        yield self.generate(*args, **kwargs).text


@pytest.mark.asyncio
async def test_chat_rewrites_hey_there_on_romanized_hindi(monkeypatch):
    rec = RecordingLLM("Hey there!")
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = User(email=f"reg-hi-{uuid.uuid4().hex[:8]}@example.com", password_hash="test")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        result = await run_chat(
            db, user.id, "Mujhe bahut pareshan ho raha hai college ki wajah se", None, None, "hi"
        )
    assert rec.calls[-1]["prompt"] == "Mujhe bahut pareshan ho raha hai college ki wajah se"
    assert result.response != "Hey there!"
    assert "Hey there" not in result.response
    assert in_target_script(result.response, "hi")
    assert "समझ" in result.response or "बताओ" in result.response


@pytest.mark.asyncio
async def test_chat_rewrites_english_on_native_kannada(monkeypatch):
    rec = RecordingLLM("I understand you feel a lot of pressure.")
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = User(email=f"reg-kn-{uuid.uuid4().hex[:8]}@example.com", password_hash="test")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        result = await run_chat(db, user.id, "ನನಗೆ ತುಂಬಾ ಒತ್ತಡವಾಗುತ್ತಿದೆ.", None, None, "kn")
    assert rec.calls[-1]["prompt"] == "ನನಗೆ ತುಂಬಾ ಒತ್ತಡವಾಗುತ್ತಿದೆ."
    assert in_target_script(result.response, "kn")


def test_clean_reply_keeps_english_on_english_hub():
    prepared = SimpleNamespace(
        prior=[],
        hub=_hub(language="en"),
        policy="listen",
    )
    assert _clean_reply("That sounds like a rough day. Want to tell me more?", prepared).startswith("That sounds")


def test_native_repair_is_longer_than_catalog_followup():
    hub = _hub(language="hi", romanized=False)
    repair = register_repair(hub)
    assert in_target_script(repair, "hi")
    assert len(repair) >= 12
    assert repair != "क्या हुआ?"


def test_clean_reply_skips_register_when_restore_will_run():
    prepared = SimpleNamespace(
        prior=[],
        hub=_hub(language="hi", romanized=False, original_text="मुझे तनाव है"),
        policy="listen",
    )
    english = "Exams can feel heavy. Do you want to say more about what is going on?"
    assert _clean_reply(english, prepared, check_register=False) == english
    assert _clean_reply(english, prepared, check_register=True) != english


@pytest.mark.asyncio
async def test_translation_assisted_restores_english_draft_before_register(monkeypatch):
    from app.core.config import get_settings
    from app.services.chat import orchestrator as orch

    rec = RecordingLLM("Exam stress is heavy. Want to tell me more about what is going on?")
    restored = "परीक्षा का तनाव भारी लग सकता है। क्या और बताना चाहेंगे?"
    settings = get_settings()
    monkeypatch.setattr(settings, "generation_path", "translation_assisted")
    monkeypatch.setattr(orch, "get_llm_provider", lambda: rec)

    class FakePipe:
        def to_english_hub(self, text, language_override=None):
            return _hub(
                language="hi",
                romanized=False,
                original_text=text,
                native_text=text,
                english_text="I am very stressed because of exams.",
            )

        def restore(self, draft, hub):
            assert "Exam stress" in draft
            return restored

    monkeypatch.setattr(orch, "language_pipeline", lambda: FakePipe())
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = User(email=f"reg-c-{uuid.uuid4().hex[:8]}@example.com", password_hash="test")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        result = await run_chat(
            db, user.id, "मुझे परीक्षा की वजह से बहुत तनाव हो रहा है।", None, None, "hi"
        )
    assert result.response == restored
    assert "क्या हुआ?" not in result.response


@pytest.mark.asyncio
async def test_direct_path_restores_english_draft_to_hindi(monkeypatch):
    from app.core.config import get_settings
    from app.services.chat import orchestrator as orch

    rec = RecordingLLM("That sounds heavy. Want to tell me more about today?")
    restored = "यह भारी लग रहा है। आज और क्या हुआ बताना चाहेंगे?"
    settings = get_settings()
    monkeypatch.setattr(settings, "generation_path", "direct")
    monkeypatch.setattr(orch, "get_llm_provider", lambda: rec)

    class FakePipe:
        def to_english_hub(self, text, language_override=None):
            return _hub(
                language="hi",
                romanized=False,
                original_text=text,
                native_text=text,
                english_text="I am very stressed.",
            )

        def restore(self, draft, hub):
            assert getattr(hub, "language", "") == "hi"
            assert "heavy" in draft.lower() or "today" in draft.lower()
            return restored

    monkeypatch.setattr(orch, "language_pipeline", lambda: FakePipe())
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = User(email=f"reg-direct-{uuid.uuid4().hex[:8]}@example.com", password_hash="test")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        result = await run_chat(db, user.id, "मुझे बहुत तनाव है", None, None, "hi")
    assert result.language == "hi"
    assert result.response == restored
    assert in_target_script(result.response, "hi")
