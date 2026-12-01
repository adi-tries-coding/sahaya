from __future__ import annotations

import re
from dataclasses import dataclass

GREETING = "GREETING"
CASUAL = "CASUAL"
CASUAL_CONVERSATION = CASUAL
EMOTIONAL_SUPPORT = "EMOTIONAL_SUPPORT"
VENTING = "VENTING"
KNOWLEDGE = "KNOWLEDGE"
MENTAL_HEALTH_INFORMATION = KNOWLEDGE
COPING_INFORMATION = "COPING_INFORMATION"
COPING_REQUEST = COPING_INFORMATION
RESOURCE_SEARCH = "RESOURCE_SEARCH"
CRISIS = "CRISIS"
JOURNAL = "JOURNAL"
MOOD = "MOOD"
GOODBYE = "GOODBYE"
FOLLOW_UP = "FOLLOW_UP"

KNOWLEDGE_INTENTS = {KNOWLEDGE, COPING_INFORMATION, RESOURCE_SEARCH}

_GREETING = re.compile(
    r"^(hi+|hii+|hello|hey+|yo|namaste|namaskar[a]?|vanakkam|salaam|salam|what's up|whats up|sup)[\s!.?]*$",
    re.I,
)
_CASUAL = re.compile(
    r"^(ok+|okay|k+|thanks|thank you|thx|hmm+|yes|yeah|yep|no|nope|cool|good|lol|lmao|haha)[\s!.]*$",
    re.I,
)
_GOODBYE = re.compile(r"^(bye|goodbye|good night|goodnight|gn|see you|cya)[\s!.]*$", re.I)
_RESOURCE = (
    "helpline",
    "hotline",
    "tele-manas",
    "tele manas",
    "14416",
    "therapist",
    "counsellor",
    "counselor",
    "psychiatrist",
    "mental-health resources",
    "mental health resources",
    "where can i get help",
    "resources in india",
)
_COPING = (
    "grounding",
    "breathing",
    "how to cope",
    "how do i cope",
    "coping",
    "techniques",
    "what helps",
    "tips for",
    "ways to deal",
    "ways to manage",
    "what should i do",
    "what do i do",
)
_KNOWLEDGE = (
    "what is",
    "what's",
    "whats",
    "what are",
    "explain",
    "tell me about",
    "define",
    "meaning of",
    "who says",
    "what does who",
)
_CASUAL_CHAT = (
    "joke",
    "python",
    "movie",
    "movies",
    "bored",
    "i'm happy",
    "im happy",
    "got a job",
    "i got a job",
    "do you know",
    "any good",
)
_VENTING = ("need to vent", "just venting", "let me rant", "i need to rant")
_SHARE = (
    "i'm sad",
    "im sad",
    "i am sad",
    "lonely",
    "i feel alone",
    "no friends",
    "dont have friends",
    "don't have friends",
    "i'm tired",
    "im tired",
    "awful",
    "horrible day",
    "awful day",
    "stressing",
    "hate college",
    "failed my",
    "my parents",
    "akela",
    "udas",
    "pareshan",
    "dukhi",
    "अकेला",
    "उदास",
    "तनाव",
    "ಒಂಟಿ",
    "தனிமை",
    "thanima",
    "ontitana",
)
_JOURNAL = ("journal", "diary", "write this down")
_MOOD = ("mood tracker", "log my mood", "track my mood")
_INFO_MARKERS = ("?", "how do", "how can", "how to", "what can", "what should")
_EMOTION = (
    ("lonely", "loneliness"),
    ("sad", "sadness"),
    ("angry", "anger"),
    ("stress", "stress"),
    ("anxious", "fear"),
    ("overwhelm", "overwhelm"),
    ("frustrat", "frustration"),
    ("happy", "joy"),
    ("confused", "confusion"),
)


@dataclass(frozen=True)
class Route:
    intent: str
    use_rag: bool
    reason: str
    emotion: str = "neutral"


def emotion_signal(text: str) -> str:
    low = (text or "").lower()
    for needle, label in _EMOTION:
        if needle in low:
            return label
    return "neutral"


def route_intent(text: str, risk_level: str = "low") -> Route:
    """Cheap heuristic router. Never calls a model."""
    emotion = emotion_signal(text)
    if risk_level == "crisis":
        return Route(CRISIS, False, "crisis_safety", emotion)
    raw = (text or "").strip()
    low = raw.lower()
    if not raw:
        return Route(CASUAL, False, "empty", emotion)
    if _GREETING.match(raw):
        return Route(GREETING, False, "greeting", emotion)
    if _GOODBYE.match(raw):
        return Route(GOODBYE, False, "goodbye", emotion)
    if _CASUAL.match(raw):
        return Route(CASUAL, False, "ack", emotion)
    if any(token in low for token in _VENTING):
        return Route(VENTING, False, "vent", emotion)
    if any(token in low for token in _SHARE):
        return Route(EMOTIONAL_SUPPORT, False, "share", emotion)
    if any(token in low for token in _CASUAL_CHAT) and not any(token in low for token in _KNOWLEDGE):
        return Route(CASUAL, False, "chat", emotion)
    if any(token in low for token in _JOURNAL):
        return Route(JOURNAL, False, "journal", emotion)
    if any(token in low for token in _MOOD):
        return Route(MOOD, False, "mood", emotion)
    if any(token in low for token in _RESOURCE):
        return Route(RESOURCE_SEARCH, False, "resource", emotion)
    if any(token in low for token in _COPING):
        return Route(COPING_INFORMATION, True, "coping", emotion)
    if any(token in low for token in _KNOWLEDGE) or low.startswith(("what ", "why ")):
        return Route(KNOWLEDGE, True, "knowledge", emotion)
    if any(marker in low for marker in _INFO_MARKERS) and len(re.findall(r"\w+", low)) >= 4:
        return Route(KNOWLEDGE, True, "question", emotion)
    if emotion in {"sadness", "loneliness", "stress", "fear", "overwhelm", "anger", "frustration"}:
        return Route(EMOTIONAL_SUPPORT, False, "share", emotion)
    return Route(CASUAL, False, "other", emotion)


def needs_llm(route: Route) -> bool:
    if route.intent in {GREETING, GOODBYE}:
        return False
    if route.reason == "ack":
        return False
    return route.intent != CRISIS


def style_hint(intent: str, language: str, romanized: bool = False, policy: str | None = None) -> str:
    from app.services.chat.policy import policy_hint, response_policy

    if policy is None:
        policy = response_policy("", type("R", (), {"intent": intent, "emotion": "neutral"})())
    return policy_hint(policy, language, romanized)


def quick_reply(route: Route, language: str, romanized: bool = False) -> str | None:
    if route.intent == CRISIS:
        return None
    if route.intent == GREETING:
        if language == "en" or romanized:
            return "Hey, what's up?"
        from app.services.language.catalog import get_language

        text = get_language(language).greeting.strip()
        if len(text) > 48:
            for sep in ("।", ".", "?", "!"):
                if sep in text:
                    return text.split(sep, 1)[0].strip() + sep
        return text
    if route.intent == GOODBYE:
        return "Take care." if language == "en" else "Bye."
    if route.reason == "ack":
        return "Yeah."
    return None
