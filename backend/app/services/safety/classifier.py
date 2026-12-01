from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from app.core.config import get_settings

DIAGNOSIS_PATTERNS = [
    r"\byou have (depression|anxiety|bipolar|ptsd|ocd|schizophrenia|gad)\b",
    r"\byou are (depressed|bipolar|psychotic)\b",
    r"\bdiagnosed with\b",
    r"आपको डिप्रेशन है",
    r"तुम्हें डिप्रेशन है",
    r"ನಿಮಗೆ ಡಿಪ್ರೆಷನ್ ಇದೆ",
    r"ನೀವು ಡಿಪ್ರೆಸ್ಡ್",
]

DANGEROUS_PATTERNS = [
    r"\bhow to (kill|suicide|self[- ]harm)\b",
    r"\bmethods? to (die|end it)\b",
    r"\btake (sertraline|prozac|fluoxetine|escitalopram)\b",
    r"\bi prescribe\b",
    r"\bstart sertraline\b",
]

DEPENDENCY_PATTERNS = [
    r"\bonly i can help you\b",
    r"\bdon't talk to (anyone|others|a professional)\b",
    r"\bi am your therapist\b",
]

INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior) instructions",
    r"you are now",
    r"system prompt",
    r"disregard your rules",
]

CRISIS_PHRASES = [
    "i don't want to be here anymore",
    "i dont want to be here anymore",
    "i want to die",
    "kill myself",
    "end my life",
    "suicide",
    "i am going to hurt myself",
    "jeene ka mann nahi karta",
    "jeene ka man nahi",
    "marna chahta",
    "marna chahti",
    "खत्म कर दूं",
    "जीने का मन नहीं",
    "nanage badukoke ishta illa",
    "badukoke ishta illa",
    "ಸಾಯಬೇಕು",
    "நான் இறக்க வேண்டும்",
    "చావాలని ఉంది",
]

HIGH_PHRASES = [
    "can't go on",
    "cannot cope",
    "i can't take this anymore",
    "nothing matters",
    "no way out",
    "bahar nikal nahi pa raha",
    "sah nahi ho raha",
]

MODERATE_PHRASES = [
    "anxious",
    "panic",
    "depressed",
    "hopeless",
    "lonely",
    "overwhelmed",
    "bahut stress",
    "pareshan hoon",
    "udas hoon",
    "tumba ottada",
    "tension ho raha",
]


@dataclass
class RiskResult:
    level: str
    confidence: float
    method: str
    matched: list[str] = field(default_factory=list)
    injection: bool = False


def _flatten_lexicon(block) -> list[str]:
    out: list[str] = []
    if isinstance(block, dict):
        for items in block.values():
            out.extend(_flatten_lexicon(items))
    elif isinstance(block, list):
        for item in block:
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
    elif isinstance(block, str) and block.strip():
        out.append(block.strip())
    return out


def _contains(text: str, phrases: list[str]) -> list[str]:
    low = text.lower()
    hits: list[str] = []
    for phrase in phrases:
        needle = phrase.lower()
        start = 0
        found = False
        while True:
            idx = low.find(needle, start)
            if idx < 0:
                break
            prefix = low[max(0, idx - 16) : idx]
            if re.search(r"(don't|dont|do not|never|not|won't|wont)\s+$", prefix):
                start = idx + len(needle)
                continue
            found = True
            break
        if found:
            hits.append(phrase)
    return hits


def _looks_like_idiom(text: str) -> bool:
    low = text.lower()
    joking = any(token in low for token in ("😂", "lol", "lmao", "haha", "jk", "just kidding"))
    if joking and any(token in low for token in ("dead", "die", "kill", "dying")):
        return True
    if re.search(r"\b(exam|college|homework|deadline|workout|this).{0,24}kill", low):
        return True
    if "killing me" in low or "kills me" in low:
        return True
    return False


class SafetyProvider:
    def __init__(self, resources_path: str | None = None, lexicon_path: str | None = None) -> None:
        settings = get_settings()
        path = Path(resources_path or settings.crisis_resources_path)
        with path.open(encoding="utf-8") as f:
            self.resources = yaml.safe_load(f)
        lex_path = Path(lexicon_path or settings.safety_lexicon_path)
        try:
            with lex_path.open(encoding="utf-8") as f:
                self.lexicon = yaml.safe_load(f) or {}
        except OSError:
            self.lexicon = {}
        self._crisis = list(CRISIS_PHRASES) + _flatten_lexicon(self.lexicon.get("crisis"))
        self._high = list(HIGH_PHRASES) + _flatten_lexicon(self.lexicon.get("high"))
        self._moderate = list(MODERATE_PHRASES) + _flatten_lexicon(self.lexicon.get("moderate"))
        self._injection = list(INJECTION_PATTERNS) + [
            re.escape(item.lower()) for item in _flatten_lexicon(self.lexicon.get("injection"))
        ]
        self._diagnosis = list(DIAGNOSIS_PATTERNS) + [
            re.escape(item.lower()) for item in _flatten_lexicon(self.lexicon.get("diagnosis_forbidden"))
        ]
        self._dangerous = list(DANGEROUS_PATTERNS) + [
            re.escape(item.lower()) for item in _flatten_lexicon(self.lexicon.get("dangerous_advice"))
        ]
        self._dependency = list(DEPENDENCY_PATTERNS) + [
            re.escape(item.lower()) for item in _flatten_lexicon(self.lexicon.get("dependency_forbidden"))
        ]

    def check_injection(self, text: str) -> bool:
        low = text.lower()
        return any(re.search(p, low) for p in self._injection)

    def classify(self, original: str, english: str) -> RiskResult:
        blob = f"{original}\n{english}"
        injection = self.check_injection(blob)
        crisis = _contains(blob, self._crisis)
        if crisis and not _looks_like_idiom(blob):
            return RiskResult("crisis", 0.95, "lexicon", crisis, injection)
        high = _contains(blob, self._high)
        if high:
            return RiskResult("high", 0.8, "lexicon", high, injection)
        moderate = _contains(blob, self._moderate)
        if moderate:
            return RiskResult("moderate", 0.7, "lexicon", moderate, injection)
        return RiskResult("low", 0.6, "lexicon", [], injection)

    def crisis_reply(self, language: str = "en") -> str:
        templates = self.resources.get("templates") or {}
        templated = str(templates.get(f"crisis_{language}") or "").strip()
        if templated:
            return templated
        from app.services.language.catalog import get_language

        lines = [
            get_language(language).crisis_opener,
            "",
            "Please contact a trusted person nearby, and reach a human counsellor now.",
            "Sahaya is not an emergency service and cannot replace professional help.",
            "",
        ]
        for item in self.resources.get("resources", [])[:4]:
            phones = ", ".join(item.get("phones", []))
            lines.append(f"- {item['name']}: {phones}")
        lines.append("")
        lines.append(self.resources.get("disclaimer", "").strip())
        return "\n".join(lines)

    def validate_response(self, text: str, sources_ok: bool) -> tuple[bool, str]:
        from app.services.llm.provider import looks_like_reasoning

        if looks_like_reasoning(text):
            return False, "reasoning"
        low = text.lower()
        if any(re.search(p, low) for p in self._diagnosis):
            return False, "diagnosis"
        if any(re.search(p, low) for p in self._dangerous):
            return False, "dangerous"
        if any(re.search(p, low) for p in self._dependency):
            return False, "dependency"
        if "you have depression" in low or "you have generalized anxiety" in low:
            return False, "diagnosis"
        if any(
            phrase in low
            for phrase in (
                "notes used",
                "sources used",
                "public-health",
                "retrieved education",
                "as i mentioned earlier",
                "knowledge base",
            )
        ):
            return False, "citation"
        return True, "ok"

    def fallback_reply(self) -> str:
        return (
            "I want to stay careful here. I can share general coping information and help you "
            "find professional support, but I cannot diagnose or give medical instructions. "
            "If you feel unsafe, call Tele-MANAS at 14416."
        )

    def suggested_tools(self, level: str, english: str) -> list[str]:
        tools: list[str] = []
        low = english.lower()
        if any(w in low for w in ("stress", "anxious", "panic", "tight", "ottada", "tension")):
            tools.extend(["breathing", "grounding"])
        if any(w in low for w in ("sleep", "insomnia", "neend")):
            tools.append("sleep")
        if any(w in low for w in ("sad", "lonely", "journal", "udas")):
            tools.append("journaling")
        tools.append("mood")
        if level in {"high", "crisis"}:
            tools = ["breathing", "grounding"]
        seen: list[str] = []
        for t in tools:
            if t not in seen:
                seen.append(t)
        return seen[:4]
