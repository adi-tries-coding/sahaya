from __future__ import annotations

import re
import unicodedata

from backend.services.language.base import LanguageResult

DEVANAGARI = range(0x0900, 0x097F)
KANNADA = range(0x0C80, 0x0CFF)
TAMIL = range(0x0B80, 0x0BFF)
TELUGU = range(0x0C00, 0x0C7F)
BENGALI = range(0x0980, 0x09FF)
GUJARATI = range(0x0A80, 0x0AFF)
GURMUKHI = range(0x0A00, 0x0A7F)
MALAYALAM = range(0x0D00, 0x0D7F)

SCRIPT_LANG = {
    "Deva": "hi",
    "Knda": "kn",
    "Taml": "ta",
    "Telu": "te",
    "Beng": "bn",
    "Gujr": "gu",
    "Guru": "pa",
    "Mlym": "ml",
    "Latn": "en",
}

ROMAN_HI = {
    "mujhe", "bahut", "nahi", "nahin", "hai", "hoon", "raha", "rahi", "tension",
    "pareshan", "udaas", "dar", "mann", "jeene", "chahta", "chahti", "yaar",
    "padhai", "ghar", "parivar", "chinta", "neend",
}
ROMAN_KN = {
    "nanage", "tumba", "illa", "ide", "agtha", "ottada", "stress", "college",
    "badukoke", "ishta", "tumbha", "thumba", "problem", "inda",
}

ENGLISH_HINTS = {
    "the", "and", "feeling", "stressed", "anxiety", "because", "about", "this",
    "that", "have", "with", "from", "your", "i'm", "im",
}


def normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text).strip()


def script_of(char: str) -> str:
    code = ord(char)
    if code in DEVANAGARI:
        return "Deva"
    if code in KANNADA:
        return "Knda"
    if code in TAMIL:
        return "Taml"
    if code in TELUGU:
        return "Telu"
    if code in BENGALI:
        return "Beng"
    if code in GUJARATI:
        return "Gujr"
    if code in GURMUKHI:
        return "Guru"
    if code in MALAYALAM:
        return "Mlym"
    if char.isascii() and char.isalpha():
        return "Latn"
    return "Zyyy"


def detect_script(text: str) -> tuple[str, bool]:
    counts: dict[str, int] = {}
    for char in text:
        if char.isspace() or not char.isalpha():
            continue
        script = script_of(char)
        counts[script] = counts.get(script, 0) + 1
    if not counts:
        return "Latn", False
    primary = max(counts, key=counts.get)
    mixed = len([k for k, v in counts.items() if v > 0 and k != "Zyyy"]) > 1
    return primary, mixed


def tokenize(text: str) -> list[str]:
    return re.findall(r"[A-Za-z\u0900-\u0D7F']+", text.lower())


class ScriptLanguageIdProvider:
    """Unicode + romanized lexicon LID. Used when IndicLID weights are absent."""

    name = "script_lexicon"

    def detect(self, text: str) -> LanguageResult:
        text = normalize(text)
        script, mixed = detect_script(text)
        romanized = script == "Latn"
        language = SCRIPT_LANG.get(script, "en")
        confidence = 0.55
        tokens = set(tokenize(text))
        if romanized:
            hi = len(tokens & ROMAN_HI)
            kn = len(tokens & ROMAN_KN)
            en = len(tokens & ENGLISH_HINTS)
            if kn >= hi and kn > 0:
                language, confidence, romanized = "kn", min(0.93, 0.6 + 0.1 * kn), True
            elif hi > 0 and hi >= en:
                language, confidence, romanized = "hi", min(0.93, 0.6 + 0.1 * hi), True
            elif en > 0:
                language, confidence, romanized = "en", min(0.9, 0.55 + 0.08 * en), False
            else:
                language, confidence, romanized = "en", 0.4, False
        else:
            confidence = 0.9
        return LanguageResult(
            language=language,
            script=script,
            romanized=romanized,
            confidence=confidence,
            original=text,
            native_text=text,
            english_text=text if language == "en" and not romanized else text,
            provider=self.name,
            mixed=mixed,
        )
