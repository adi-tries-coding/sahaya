from __future__ import annotations

from dataclasses import dataclass

from app.services.chat.router import Route, emotion_signal, route_intent


@dataclass
class ConversationState:
    """Internal routing memory only. Never shown to the user or dumped as analysis."""

    topic: str = ""
    intent: str = "CASUAL"
    emotion: str = "neutral"
    use_rag: bool = False


def infer_state(user_text: str, risk_level: str, prior: list[dict] | None = None) -> ConversationState:
    route: Route = route_intent(user_text, risk_level)
    topic = _topic(user_text)
    if not topic and prior:
        for turn in reversed(prior):
            if turn.get("role") == "user":
                topic = _topic(str(turn.get("text") or ""))
                if topic:
                    break
    return ConversationState(
        topic=topic,
        intent=route.intent,
        emotion=route.emotion or emotion_signal(user_text),
        use_rag=route.use_rag,
    )


def _topic(text: str) -> str:
    low = (text or "").lower()
    for word in (
        "exam",
        "college",
        "friend",
        "lonely",
        "parent",
        "job",
        "python",
        "movie",
        "sleep",
        "anxiety",
    ):
        if word in low:
            return word
    return ""
