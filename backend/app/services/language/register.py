"""Outbound register/script checks.

Does not translate. Does not claim fluent Hindi/Kannada. Catches replies that
are clearly in the wrong script, or a thin English greeting on Indic input.
"""

from __future__ import annotations

import re

from app.services.language.catalog import get_language
from app.services.language.pipeline import in_target_script

THIN_ENGLISH = re.compile(
    r"^(hey there|hi+|hello|hey|yo)[!.,\s]*$",
    re.I,
)

# Live M4 produced "संभaal" and "ಯೇuve". Separate words like "college" are allowed.
GLUED_LATIN = re.compile(r"[\u0900-\u0D7F][A-Za-z]{2,}|[A-Za-z]{2,}[\u0900-\u0D7F]")
_SPLIT_GLUED = (
    re.compile(r"([\u0900-\u0D7F]+)([A-Za-z]{2,})"),
    re.compile(r"([A-Za-z]{2,})([\u0900-\u0D7F]+)"),
)

ROMAN_REPAIR = {
    "hi": "Samajh nahi paya theek se. Thoda aur batao?",
    "kn": "Sari agalilla. Innu heli?",
}
NATIVE_REPAIR = {
    "hi": "समझ नहीं आया। थोड़ा और बताओ? मैं सुन रहा हूँ।",
    "kn": "ಸರಿಯಾಗಿ ಅರ್ಥವಾಗಲಿಲ್ಲ. ಇನ್ನೂ ಹೇಳಿ? ನಾನು ಕೇಳುತ್ತಿದ್ದೇನೆ.",
}


def detach_glued_latin(text: str) -> str:
    out = text or ""
    for pattern in _SPLIT_GLUED:
        out = pattern.sub(r"\1 \2", out)
    return out


def looks_like_register_miss(reply: str, hub) -> bool:
    lang = getattr(hub, "language", "en") or "en"
    romanized = bool(getattr(hub, "romanized", False))
    if lang == "en" and not romanized:
        return False
    text = (reply or "").strip()
    if not text:
        return True
    if THIN_ENGLISH.match(text):
        return True
    if not romanized and lang != "en":
        if not in_target_script(text, lang):
            return True
        if GLUED_LATIN.search(text):
            return True
    return False


def register_repair(hub, policy: str = "listen") -> str:
    lang = getattr(hub, "language", "en") or "en"
    romanized = bool(getattr(hub, "romanized", False))
    spec = get_language(lang)
    if spec.code == "en":
        return "I missed that. Can you say it again in a different way?"
    if romanized:
        return ROMAN_REPAIR.get(spec.code, spec.followup)
    return NATIVE_REPAIR.get(spec.code, spec.followup)


def keep_or_repair(reply: str, hub, policy: str = "listen") -> str:
    if not looks_like_register_miss(reply, hub):
        return reply
    detached = detach_glued_latin(reply or "")
    if detached != (reply or "") and not looks_like_register_miss(detached, hub):
        return detached
    return register_repair(hub, policy)
