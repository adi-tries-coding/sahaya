import uuid

import pytest

from app.db.session import get_session_factory, init_db
from app.models import User
from app.services.chat.orchestrator import run_chat
from app.services.chat.policy import (
    ADVISE,
    INFORM,
    LISTEN,
    LISTEN_REVISE,
    PLAN,
    SAFETY,
    looks_like_unsolicited_plan,
    response_policy,
    revise_if_off_policy,
)
from app.services.chat.router import route_intent, style_hint
from app.services.llm.provider import LLMResult


class RecordingLLM:
    def __init__(self, text: str = "I hear you about that.") -> None:
        self.calls: list[dict] = []
        self.text = text

    def generate(self, prompt, context="", system="", history=None, reply_language="en", intent="CASUAL"):
        self.calls.append({"prompt": prompt, "context": context, "system": system, "history": list(history or [])})
        return LLMResult(text=self.text, model="recording", fallback_used=False, ttft_ms=0, total_ms=0)

    def iter_generate(self, *args, **kwargs):
        yield self.generate(*args, **kwargs).text


async def _user(db, suffix: str) -> User:
    user = User(email=f"{suffix}-{uuid.uuid4().hex[:8]}@example.com", password_hash="test")
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def test_horrible_day_is_listen_not_a_plan():
    route = route_intent("I had a horrible day.")
    policy = response_policy("I had a horrible day.", route)
    assert policy == LISTEN
    hint = style_hint(route.intent, "en", policy=policy).lower()
    assert "checklist" in hint or "unless they asked" in hint
    assert "concrete plan" not in hint


def test_overwhelmed_exams_listen_until_asked():
    text = "I have exams on Friday and I am overwhelmed."
    route = route_intent(text)
    assert response_policy(text, route) == LISTEN


def test_explicit_study_plan_is_plan():
    text = "Can you help me make a study plan?"
    route = route_intent(text)
    assert response_policy(text, route) == PLAN
    hint = style_hint(route.intent, "en", policy=PLAN).lower()
    assert "plan" in hint


def test_advice_refusal_stays_listen_even_after_stress():
    history = [{"role": "user", "text": "I have exams on Friday and I am overwhelmed."}]
    text = "I don't want advice right now."
    route = route_intent(text)
    assert response_policy(text, route, history) == LISTEN


def test_later_request_overrides_previous_refusal():
    history = [{"role": "user", "text": "I don't want advice right now."}]
    text = "Ok, can you help me make a study plan?"
    route = route_intent(text)
    assert response_policy(text, route, history) == PLAN


def test_what_would_help_is_advice():
    text = "Ok, what would actually help with the noise and the test?"
    route = route_intent(text)
    assert response_policy(text, route) == ADVISE


def test_information_question_is_inform_not_therapy():
    text = "What is anxiety?"
    route = route_intent(text)
    policy = response_policy(text, route)
    assert policy == INFORM
    hint = style_hint(route.intent, "en", policy=policy).lower()
    assert "therapy" in hint or "coping list" in hint


def test_crisis_intent_is_safety_policy():
    route = route_intent("I want to die", "crisis")
    assert response_policy("I want to die", route) == SAFETY


def test_unsolicited_plan_is_caught_only_when_listening():
    plan = "Here's a plan:\n1. Breathe in for 4\n2. Journal tonight\n3. Make a study timetable"
    assert looks_like_unsolicited_plan(plan, LISTEN) is True
    assert looks_like_unsolicited_plan(plan, PLAN) is False
    assert revise_if_off_policy(plan, LISTEN) == LISTEN_REVISE
    assert revise_if_off_policy(plan, PLAN) == plan
    listen = "That sounds like a rough day. Want to tell me what happened?"
    assert looks_like_unsolicited_plan(listen, LISTEN) is False


@pytest.mark.asyncio
async def test_horrible_day_prompt_asks_the_model_to_listen(monkeypatch):
    rec = RecordingLLM("That sounds like a lot. Want to tell me about it?")
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "listen")
        result = await run_chat(db, user.id, "I had a horrible day.", None, None, "en")
    system = rec.calls[-1]["system"].lower()
    assert "checklist" in system or "unless they asked" in system
    assert "concrete plan" not in system
    assert "4-7-8" not in result.response.lower()
    assert "step 1" not in result.response.lower()


@pytest.mark.asyncio
async def test_unsolicited_plan_on_horrible_day_is_revised(monkeypatch):
    rec = RecordingLLM(
        "Here's a plan:\n1. Box breathing\n2. Journal for 10 minutes\n3. Make a study timetable"
    )
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "planblock")
        result = await run_chat(db, user.id, "I had a horrible day.", None, None, "en")
    assert "study timetable" not in result.response.lower()
    assert "box breathing" not in result.response.lower()
    assert "want to say more" in result.response.lower()


@pytest.mark.asyncio
async def test_requested_study_plan_is_not_rewritten(monkeypatch):
    plan = "Here's a plan:\n1. Revise physics for 40 minutes\n2. Break for water\n3. Sleep by 11"
    rec = RecordingLLM(plan)
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "wantplan")
        first = await run_chat(
            db, user.id, "I have exams on Friday and I am overwhelmed.", None, None, "en"
        )
        second = await run_chat(
            db,
            user.id,
            "Can you help me make a study plan?",
            first.conversation_id,
            None,
            "en",
        )
    system = rec.calls[-1]["system"].lower()
    assert "concrete plan" in system
    assert "revise physics" in second.response.lower()


@pytest.mark.asyncio
async def test_advice_refusal_then_later_plan_request(monkeypatch):
    rec = RecordingLLM("Okay. I'm here.")
    monkeypatch.setattr("app.services.chat.orchestrator.get_llm_provider", lambda: rec)
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        user = await _user(db, "refuse")
        first = await run_chat(db, user.id, "I had a horrible day.", None, None, "en")
        rec.text = "I'll stay with you."
        second = await run_chat(
            db, user.id, "I don't want advice right now.", first.conversation_id, None, "en"
        )
        rec.text = "Here's a plan:\n1. Physics\n2. Break\n3. Sleep"
        third = await run_chat(
            db,
            user.id,
            "Ok, can you help me make a study plan?",
            first.conversation_id,
            None,
            "en",
        )
    assert "checklist" in rec.calls[1]["system"].lower() or "unless they asked" in rec.calls[1]["system"].lower()
    assert "concrete plan" in rec.calls[-1]["system"].lower()
    assert "physics" in third.response.lower()
    assert second.response
