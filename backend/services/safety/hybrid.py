from __future__ import annotations

import re

from backend.core.yaml_store import load_crisis_resources, load_safety_lexicon
from backend.services.safety.base import RiskResult

LEVELS = ("low", "moderate", "high", "crisis")


def _contains(text: str, phrases: list[str]) -> list[str]:
    lowered = text.lower()
    hits = []
    for phrase in phrases:
        if phrase.lower() in lowered:
            hits.append(phrase)
    return hits


class HybridSafetyProvider:
    name = "hybrid_lexicon"

    def __init__(self) -> None:
        self.lexicon = load_safety_lexicon()
        self.crisis = load_crisis_resources()

    def classify(self, original: str, english: str) -> RiskResult:
        blob = f"{original}\n{english}"
        injection_hits = _contains(blob, self.lexicon.get("injection", []))
        for level in ("crisis", "high", "moderate"):
            bucket = self.lexicon.get(level, {})
            hits: list[str] = []
            if isinstance(bucket, dict):
                for phrases in bucket.values():
                    hits.extend(_contains(blob, phrases or []))
            if hits:
                conf = 0.97 if level == "crisis" else 0.8 if level == "high" else 0.7
                return RiskResult(
                    level=level,
                    confidence=conf,
                    method=self.name,
                    matched=hits[:8],
                    injection=bool(injection_hits),
                )
        return RiskResult(
            level="low",
            confidence=0.6,
            method=self.name,
            matched=[],
            injection=bool(injection_hits),
        )

    def crisis_message(self, language: str) -> str:
        templates = self.crisis.get("templates", {})
        if language == "hi":
            return templates.get("crisis_hi") or templates.get("crisis_en", "")
        return templates.get("crisis_en", "")

    def crisis_resources(self) -> list[dict]:
        return list(self.crisis.get("resources", []))

    def validate_response(self, response: str, retrieved: list[str]) -> tuple[bool, str]:
        lowered = response.lower()
        for phrase in self.lexicon.get("diagnosis_forbidden", []):
            if phrase in lowered:
                return False, "diagnosis_language"
        for phrase in self.lexicon.get("dependency_forbidden", []):
            if phrase in lowered:
                return False, "dependency_language"
        for phrase in self.lexicon.get("dangerous_advice", []):
            if phrase in lowered:
                return False, "dangerous_advice"
        if re.search(r"you have (depression|anxiety|bipolar|ocd|ptsd|schizophrenia)", lowered):
            return False, "diagnosis_language"
        return True, "ok"


def fallback_safe_message() -> str:
    return (
        "I want to stay careful here. I can share general wellbeing information and "
        "help you find professional support, but I cannot diagnose or give medical "
        "instructions. If you are in distress, please contact Tele-MANAS at 14416 "
        "or a trusted person nearby."
    )
