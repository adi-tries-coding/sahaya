"""Lightweight response policy. Guides the LLM; does not replace it with templates."""

from __future__ import annotations

import re

LISTEN = "listen"
INFORM = "inform"
ADVISE = "advise"
PLAN = "plan"
AMBIGUOUS = "ambiguous"
SAFETY = "safety"

LISTEN_REVISE = (
    "That sounds heavy. I'm here with you — want to say more about what happened?"
)

# Only used when the user did not ask for a plan. Not a ban on numbered lists in PLAN/ADVISE.
UNSOLICITED_PLAN_MARKERS = (
    "here's a plan",
    "here is a plan",
    "here's a checklist",
    "here is a checklist",
    "coping checklist",
    "follow these steps",
    "try this breathing exercise",
    "4-7-8 breathing",
    "box breathing",
    "make a study timetable",
)
NUMBERED_STEPS = re.compile(r"(?m)^\s*\d+[\.\)]\s+\S")

ADVICE_REQUEST = (
    "what should i do",
    "what do i do",
    "can you help me",
    "help me make",
    "give me advice",
    "i need advice",
    "any tips",
    "what would help",
    "what would actually help",
)
PLAN_REQUEST = (
    "study plan",
    "make a plan",
    "help me plan",
    "planning",
    "schedule",
)
ADVICE_REFUSAL = (
    "don't want advice",
    "dont want advice",
    "no advice",
    "just listen",
    "i don't want advice",
    "not looking for advice",
    "i just need to vent",
    "just need to vent",
)


def _blob(text: str, history: list[dict] | None) -> str:
    parts = [(text or "").lower()]
    for turn in history or []:
        if turn.get("role") == "user":
            parts.append(str(turn.get("text") or "").lower())
    return "\n".join(parts)


def asks_for_plan(text: str) -> bool:
    low = (text or "").lower()
    return any(token in low for token in PLAN_REQUEST)


def asks_for_advice(text: str) -> bool:
    low = (text or "").lower()
    return any(token in low for token in ADVICE_REQUEST) or asks_for_plan(text)


def refuses_advice(text: str, history: list[dict] | None = None) -> bool:
    low = (text or "").lower()
    if any(token in low for token in ADVICE_REFUSAL):
        return True
    recent = _blob("", history)
    return any(token in recent for token in ADVICE_REFUSAL)


def response_policy(text: str, route, history: list[dict] | None = None) -> str:
    intent = getattr(route, "intent", "") or ""
    if intent == "CRISIS":
        return SAFETY
    if asks_for_plan(text):
        return PLAN
    if asks_for_advice(text):
        return ADVISE
    if refuses_advice(text, history):
        return LISTEN
    if intent in {"KNOWLEDGE", "COPING_INFORMATION", "RESOURCE_SEARCH"}:
        return INFORM
    if intent in {"EMOTIONAL_SUPPORT", "VENTING"}:
        return LISTEN
    if getattr(route, "emotion", "neutral") not in {"neutral", ""}:
        return AMBIGUOUS
    return LISTEN if intent in {"CASUAL"} else INFORM


def looks_like_unsolicited_plan(text: str, policy: str) -> bool:
    if policy not in {LISTEN, AMBIGUOUS}:
        return False
    body = text or ""
    low = body.lower()
    if any(marker in low for marker in UNSOLICITED_PLAN_MARKERS):
        return True
    return len(NUMBERED_STEPS.findall(body)) >= 3


def revise_if_off_policy(text: str, policy: str) -> str:
    if looks_like_unsolicited_plan(text, policy):
        return LISTEN_REVISE
    return text


def policy_hint(policy: str, language: str, romanized: bool = False) -> str:
    from app.services.language.catalog import reply_instruction

    lang = reply_instruction(language, romanized)
    if policy == LISTEN:
        extra = (
            "Acknowledge what they said. Invite them to share more if it helps. "
            "Do not give a plan, checklist, or exercise unless they asked."
        )
    elif policy == ADVISE:
        extra = "They asked for help. Give a few practical suggestions tied to what they said."
    elif policy == PLAN:
        extra = "They asked for a plan. Offer a short, concrete plan tied to their situation."
    elif policy == INFORM:
        extra = "Answer the question. Do not turn it into therapy or a coping list."
    elif policy == AMBIGUOUS:
        extra = "Stay with the feeling. Ask one gentle clarifying question. Do not assume crisis."
    elif policy == SAFETY:
        extra = "Safety first. Do not add extra advice around the crisis resources."
    else:
        extra = ""
    return f"{lang} {extra}".strip()
