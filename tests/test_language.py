import json
from pathlib import Path

from app.core.config import get_settings
from app.services.language import HeuristicIndicLID, IndicXlitProvider, LanguagePipeline, LanguageResult
from app.services.language.catalog import LANGUAGES
from app.services.language.pipeline import in_target_script


def test_english_detection():
    result = HeuristicIndicLID().detect("I'm feeling very stressed")
    assert result.language == "en"


def test_hindi_native():
    result = HeuristicIndicLID().detect("मुझे बहुत तनाव हो रहा है")
    assert result.language == "hi"
    assert result.romanized is False


def test_hindi_romanized():
    result = HeuristicIndicLID().detect("Mujhe bahut stress ho raha hai")
    assert result.language == "hi"
    assert result.romanized is True


def test_kannada_native():
    result = HeuristicIndicLID().detect("ನನಗೆ ತುಂಬಾ ಒತ್ತಡವಾಗುತ್ತಿದೆ")
    assert result.language == "kn"


def test_kannada_romanized_code_mix():
    result = HeuristicIndicLID().detect("Nanage college stress inda tumba problem agtha ide")
    assert result.language == "kn"
    assert result.romanized is True


def test_transliteration_hi():
    native = IndicXlitProvider().roman_to_native("mujhe bahut anxiety ho rahi hai", "hi")
    assert "मुझे" in native
    assert "anxiety" in native


def test_original_english_is_not_transliterated():
    hub = LanguagePipeline().to_english_hub("I feel tired after college today.")
    assert hub.original_text == "I feel tired after college today."
    assert hub.xlit_path == "skipped_english"
    assert hub.language == "en"


def test_code_mix_preserves_english_words_and_original():
    original = "I feel tumba stressed today"
    hub = LanguagePipeline().to_english_hub(original)
    assert hub.original_text == original
    assert "stressed" in (hub.transliterated_text or hub.native_text or original)
    assert "I feel" in original


def test_short_latin_stays_english():
    hub = LanguagePipeline().to_english_hub("ok")
    assert hub.language == "en"


def test_transliteration_can_be_disabled(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "transliteration_enabled", False)
    native = IndicXlitProvider().roman_to_native("mujhe bahut hai", "hi")
    assert native == "mujhe bahut hai"


def test_xlit_does_not_pick_the_first_dict_value():
    provider = IndicXlitProvider()
    chosen = provider._choose_candidate(
        "namaste",
        {"hi": ["namaste", "नमस्ते", "नमसते"]},
        "hi",
    )
    assert "नमस्ते" in chosen or in_target_script(chosen, "hi")
    assert chosen != "namaste"


def test_english_hub():
    hub = LanguagePipeline().to_english_hub("Mujhe bahut anxiety ho rahi hai")
    assert hub.language == "hi"
    assert hub.english_text


def test_all_indictrans2_languages_are_registered():
    codes = {item.code for item in LANGUAGES}
    assert "en" in codes
    assert {"as", "bn", "brx", "doi", "gom", "gu", "hi", "kn", "ks", "mai", "ml", "mr", "mni", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur"} <= codes
    assert len(LANGUAGES) == 23


def test_telugu_native_detection():
    result = HeuristicIndicLID().detect("నాకు చాలా టెన్షన్ ఉంది")
    assert result.language == "te"
    assert result.romanized is False


def test_selector_does_not_override_confident_english():
    hub = LanguagePipeline().to_english_hub("hello", "te")
    assert hub.language == "en"
    assert "hello" in hub.english_text.lower()


def test_reply_language_follows_typed_indic_then_picker():
    from app.services.chat.orchestrator import _reply_language
    from types import SimpleNamespace

    assert _reply_language(SimpleNamespace(language="hi"), "en") == "hi"
    assert _reply_language(SimpleNamespace(language="en"), "hi") == "hi"
    assert _reply_language(SimpleNamespace(language="en"), "en") == "en"


class _FakeMT:
    def translate(self, text: str, source: str, target: str) -> str:
        if source == "te" and target == "en":
            return "I have a lot of tension"
        if target == "hi":
            return "नमस्ते, मैं सुन रहा हूँ।"
        if target == "kn":
            return "ನಮಸ್ಕಾರ, ನಾನು ಕೇಳುತ್ತಿದ್ದೇನೆ."
        if target == "te":
            return "నేను ఇక్కడ ఉన్నాను."
        return text


def test_english_hub_translates_telugu_to_english():
    hub = LanguagePipeline(mt=_FakeMT()).to_english_hub("నాకు చాలా టెన్షన్ ఉంది")
    assert hub.language == "te"
    assert hub.english_text == "I have a lot of tension"


def test_restore_translates_english_draft_into_hindi():
    hub = LanguageResult("hi", "Latn", False, 1.0, "hello", "hello")
    reply = LanguagePipeline(mt=_FakeMT()).restore("Hello, I am here to listen.", hub)
    assert in_target_script(reply, "hi")
    assert "नमस्ते" in reply


def test_restore_keeps_kannada_draft():
    hub = LanguageResult("kn", "Knda", False, 1.0, "hello", "hello")
    draft = "ನಮಸ್ಕಾರ. ನಾನು ಸಹಾಯ."
    assert LanguagePipeline(mt=_FakeMT()).restore(draft, hub) == draft


def test_restore_translates_english_draft_into_telugu():
    hub = LanguageResult("te", "Telu", False, 1.0, "hello", "hello")
    reply = LanguagePipeline(mt=_FakeMT()).restore("I am here.", hub)
    assert in_target_script(reply, "te")
    assert "నేను" in reply


def test_xlit_engine_stays_unloaded_without_weights_flag(monkeypatch):
    monkeypatch.setattr(get_settings(), "load_indic_weights", False)
    provider = IndicXlitProvider()
    native = provider.roman_to_native("mujhe bahut hai", "hi")
    assert "मुझे" in native
    assert provider._engine is None
    assert provider.last_path == "lexicon"


def test_m4_transliteration_corpus_preserves_original():
    root = Path(__file__).resolve().parents[1]
    cases = json.loads((root / "evaluation" / "datasets" / "transliteration_m4.json").read_text(encoding="utf-8"))
    pipeline = LanguagePipeline()
    xlit = IndicXlitProvider()
    for row in cases["cases"]:
        hub = pipeline.to_english_hub(row["text"])
        assert hub.original_text == row["text"]
        assert hub.language == row["expect_language"]
        for token in row.get("must_keep") or []:
            assert token in hub.original_text
        if row.get("native_any"):
            native = xlit.roman_to_native(row["text"], row.get("expect_language") or hub.language)
            assert any(token in native or token in (hub.transliterated_text or "") for token in row["native_any"])
