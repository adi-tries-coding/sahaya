from types import SimpleNamespace

from app.core.config import get_settings
from app.services.chat.orchestrator import _llm_user_text, _stream_live
from app.services.language import IndicTrans2Provider, LanguagePipeline


def _hub(**kwargs):
    data = {
        "language": "en",
        "english_text": "hello",
        "original_text": "hello",
        "native_text": "hello",
        "romanized": False,
    }
    data.update(kwargs)
    return SimpleNamespace(**data)


def test_default_generation_path_is_direct():
    assert get_settings().generation_path == "direct"
    assert get_settings().load_indic_weights is False


def test_direct_path_sends_original_user_text(monkeypatch):
    monkeypatch.setattr(get_settings(), "generation_path", "direct")
    hub = _hub(language="hi", english_text="I am sad", original_text="मैं उदास हूँ", native_text="मैं उदास हूँ")
    prepared = SimpleNamespace(hub=hub, user_text="मैं उदास हूँ")
    assert _stream_live(hub) is False
    assert _llm_user_text(prepared) == "मैं उदास हूँ"


def test_translation_assisted_uses_english_only_when_it_differs(monkeypatch):
    monkeypatch.setattr(get_settings(), "generation_path", "translation_assisted")
    hub = _hub(language="hi", english_text="I am sad", original_text="मैं उदास हूँ", native_text="मैं उदास हूँ")
    prepared = SimpleNamespace(hub=hub, user_text="मैं उदास हूँ")
    assert _stream_live(hub) is False
    assert _llm_user_text(prepared) == "I am sad"


def test_translation_assisted_keeps_original_when_english_hub_is_unchanged(monkeypatch):
    monkeypatch.setattr(get_settings(), "generation_path", "translation_assisted")
    original = "mujhe dukh hai"
    hub = _hub(language="hi", english_text=original, original_text=original, native_text=original)
    prepared = SimpleNamespace(hub=hub, user_text=original)
    assert _stream_live(hub) is False
    assert _llm_user_text(prepared) == original


def test_pipeline_keeps_original_on_both_paths():
    original = "Mujhe bahut anxiety ho rahi hai"
    hub = LanguagePipeline().to_english_hub(original)
    assert hub.original_text == original
    assert hub.language == "hi"


def test_indictrans2_does_not_download_or_rewrite_en_to_indic(monkeypatch):
    monkeypatch.setattr(get_settings(), "load_indic_weights", False)

    def boom(*args, **kwargs):
        raise AssertionError("must not download translation weights")

    monkeypatch.setattr("transformers.AutoTokenizer.from_pretrained", boom, raising=False)
    provider = IndicTrans2Provider()
    assert provider.translate("hello", "en", "en") == "hello"
    assert provider.translate("hello", "en", "hi") == "hello"
    assert provider._en_indic is None
    assert provider._indic_en is None
