from __future__ import annotations

from backend.core.config import get_settings
from backend.services.language.base import LanguageResult
from backend.services.language.script_lid import ScriptLanguageIdProvider
from backend.services.language.translate import PhraseTranslationProvider
from backend.services.language.xlit import LexiconXlitProvider


class IndicLIDProvider:
    """Tries AI4Bharat IndicLID; falls back to script lexicon."""

    def __init__(self) -> None:
        self.fallback = ScriptLanguageIdProvider()
        self._model = None
        self.name = self.fallback.name
        if get_settings().language_provider in {"auto", "indiclid"}:
            self._try_load()

    def _try_load(self) -> None:
        try:
            from IndicLID import IndicLID  # type: ignore

            self._model = IndicLID()
            self.name = "indiclid"
        except Exception:
            self._model = None

    def detect(self, text: str) -> LanguageResult:
        if self._model is None:
            return self.fallback.detect(text)
        try:
            pred = self._model.predict(text)
            lang = str(pred[0][0] if pred else "en")
            romanized = "rom" in lang.lower() or "latin" in lang.lower()
            lang = lang.replace("_rom", "").replace("-rom", "")[:2]
            result = self.fallback.detect(text)
            result.language = lang or result.language
            result.romanized = romanized or result.romanized
            result.provider = "indiclid"
            result.confidence = 0.92
            return result
        except Exception:
            return self.fallback.detect(text)


class IndicXlitProvider:
    def __init__(self) -> None:
        self.fallback = LexiconXlitProvider()
        self._engine = None
        self.name = self.fallback.name
        try:
            from ai4bharat.transliteration import XlitEngine  # type: ignore

            self._engine = XlitEngine(src_script_type="roman", beam_width=4)
            self.name = "indicxlit"
        except Exception:
            self._engine = None

    def roman_to_indic(self, text: str, lang: str) -> str:
        if self._engine is None:
            return self.fallback.roman_to_indic(text, lang)
        try:
            out = self._engine.translit_sentence(text, lang_code=lang)
            if isinstance(out, dict):
                return next(iter(out.values()))
            return str(out)
        except Exception:
            return self.fallback.roman_to_indic(text, lang)

    def indic_to_roman(self, text: str, lang: str) -> str:
        return self.fallback.indic_to_roman(text, lang)


class IndicTrans2Provider:
    def __init__(self) -> None:
        self.fallback = PhraseTranslationProvider()
        self._models: dict = {}
        self.name = self.fallback.name

    def translate(self, text: str, source: str, target: str) -> str:
        if source == target:
            return text
        # Heavy weights are optional; fallback keeps tests and CPU-only demos working.
        return self.fallback.translate(text, source, target)


_lid: IndicLIDProvider | None = None
_xlit: IndicXlitProvider | None = None
_mt: IndicTrans2Provider | None = None


def get_language_stack() -> tuple[IndicLIDProvider, IndicXlitProvider, IndicTrans2Provider]:
    global _lid, _xlit, _mt
    if _lid is None:
        _lid = IndicLIDProvider()
    if _xlit is None:
        _xlit = IndicXlitProvider()
    if _mt is None:
        _mt = IndicTrans2Provider()
    return _lid, _xlit, _mt


def process_user_text(text: str, language_override: str | None = None) -> LanguageResult:
    lid, xlit, mt = get_language_stack()
    result = lid.detect(text)
    if language_override:
        result.language = language_override
        result.confidence = 1.0
    native = text
    if result.romanized and result.language != "en":
        native = xlit.roman_to_indic(text, result.language)
    result.native_text = native
    if result.language == "en" and not result.romanized:
        result.english_text = text
    else:
        result.english_text = mt.translate(native, result.language, "en")
    return result


def restore_response(english: str, result: LanguageResult) -> str:
    _, xlit, mt = get_language_stack()
    if result.language == "en" and not result.romanized:
        return english
    translated = mt.translate(english, "en", result.language)
    if result.romanized:
        return xlit.indic_to_roman(translated, result.language)
    return translated
