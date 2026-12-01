from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class LanguageResult:
    language: str
    script: str
    romanized: bool
    confidence: float
    original: str
    native_text: str
    english_text: str
    provider: str
    mixed: bool = False


class LanguageIdProvider(Protocol):
    def detect(self, text: str) -> LanguageResult: ...


class TransliterationProvider(Protocol):
    def roman_to_indic(self, text: str, lang: str) -> str: ...

    def indic_to_roman(self, text: str, lang: str) -> str: ...


class TranslationProvider(Protocol):
    def translate(self, text: str, source: str, target: str) -> str: ...
