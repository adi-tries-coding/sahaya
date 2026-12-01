import uuid

import pytest

from app.services.speech import SpeechProvider


def test_voicestudio_speaks_english_and_indic(monkeypatch):
    from app.core.config import get_settings
    from app.services import speech as speech_mod

    monkeypatch.setenv("VOICESTUDIO_ENABLED", "true")
    get_settings.cache_clear()
    calls: list[tuple[str, str]] = []

    def fake(text: str, language: str, voice: str | None = None):
        calls.append((text, language))
        return b"RIFF-" + language.encode(), "audio/wav"

    monkeypatch.setattr(speech_mod, "_voicestudio_synthesize", fake)
    provider = SpeechProvider()
    for lang, spoken in (
        ("en", "Hello from Sahaya"),
        ("hi", "नमस्ते"),
        ("kn", "ನಮಸ್ಕಾರ"),
        ("ta", "வணக்கம்"),
        ("te", "నమస్కారం"),
        ("ml", "നമസ്കാരം"),
    ):
        audio, media = provider.synthesize(spoken, lang)
        assert audio == b"RIFF-" + lang.encode()
        assert media == "audio/wav"
    assert [item[1] for item in calls] == ["en", "hi", "kn", "ta", "te", "ml"]
    get_settings.cache_clear()


def test_voicestudio_payload_sends_reply_language(monkeypatch):
    from app.core.config import get_settings
    from app.services.speech import _voicestudio_payload

    monkeypatch.setenv("VOICESTUDIO_MODEL", "omnivoice")
    monkeypatch.setenv("VOICESTUDIO_VOICE", "demo0001")
    get_settings.cache_clear()
    payload = _voicestudio_payload("मैं यहाँ हूँ", "hi-IN")
    assert payload["language"] == "hi"
    assert payload["model"] == "omnivoice"
    assert payload["voice"] == "demo0001"
    assert payload["input"] == "मैं यहाँ हूँ"
    get_settings.cache_clear()


def test_voicestudio_payload_uses_selected_design_voice(monkeypatch):
    from app.core.config import get_settings
    from app.services import speech as speech_mod

    monkeypatch.setenv("VOICESTUDIO_VOICE", "demo0001")
    get_settings.cache_clear()
    monkeypatch.setattr(
        speech_mod,
        "_load_voicestudio_voices",
        lambda: [
            {
                "id": "indian_support_agent",
                "name": "The Helpdesk",
                "group": "designed",
                "voice": "demo0001",
                "instruct": "female, young adult, moderate pitch, indian accent",
            }
        ],
    )
    payload = speech_mod._voicestudio_payload("Hello", "en", "indian_support_agent")
    assert payload["voice"] == "demo0001"
    assert payload["instruct"] == "female, young adult, moderate pitch, indian accent"
    get_settings.cache_clear()


def test_neural_voice_is_preferred_over_espeak(monkeypatch):
    from app.core.config import get_settings
    from app.services import speech as speech_mod

    monkeypatch.setattr(get_settings(), "load_tts", True)
    monkeypatch.setattr(speech_mod, "_voicestudio_synthesize", lambda text, language, voice=None: None)
    monkeypatch.setattr(speech_mod, "_piper_synthesize", lambda text, language: b"RIFF-neural-" + language.encode())
    monkeypatch.setattr(speech_mod, "_mms_synthesize", lambda text, language: b"")
    monkeypatch.setattr(speech_mod, "_espeak_synthesize", lambda text, language: b"RIFF-espeak")

    provider = SpeechProvider()
    for lang in ("en", "hi", "kn", "ta", "te", "ml"):
        audio, media = provider.synthesize("hello", lang)
        assert audio == b"RIFF-neural-" + lang.encode()
        assert media == "audio/wav"


def test_select_voice_prefers_hindi_sapi_id():
    from app.services.speech import _select_voice

    class Voice:
        def __init__(self, ident: str, name: str) -> None:
            self.id = ident
            self.name = name
            self.languages = []

    class Engine:
        def __init__(self) -> None:
            self.chosen = None
            self._voices = [
                Voice("TTS_MS_EN-US_ZIRA", "Microsoft Zira English"),
                Voice("TTS_MS_HI-IN_HEMANT_11.0", "Microsoft Hemant Desktop - Hindi"),
            ]

        def getProperty(self, name: str):
            return self._voices if name == "voices" else None

        def setProperty(self, name: str, value: str) -> None:
            if name == "voice":
                self.chosen = value

    engine = Engine()
    assert _select_voice(engine, "hi") is True
    assert engine.chosen and "HI-IN" in engine.chosen


def test_select_voice_skips_english_when_hindi_is_missing():
    from app.services.speech import _select_voice

    class Voice:
        def __init__(self, ident: str, name: str) -> None:
            self.id = ident
            self.name = name
            self.languages = ["en-US"]

    class Engine:
        def __init__(self) -> None:
            self.chosen = None
            self._voices = [Voice("TTS_MS_EN-US_ZIRA", "Microsoft Zira Desktop - English")]

        def getProperty(self, name: str):
            return self._voices if name == "voices" else None

        def setProperty(self, name: str, value: str) -> None:
            self.chosen = value

    engine = Engine()
    assert _select_voice(engine, "hi") is False
    assert engine.chosen is None


def test_speech_status_is_unavailable_without_weights():
    info = SpeechProvider().status()
    assert info["stt"] is False
    assert info["tts"] is False
    assert info["autoplay"] is False
    assert info["load_asr_weights"] is False
    assert "typing" in (info["reason"] or "").lower()


def test_push_to_talk_must_not_autoplay_crisis():
    info = SpeechProvider().status()
    assert info["autoplay"] is False


def test_transcribe_without_weights_does_not_raise():
    result = SpeechProvider().transcribe(b"not-real-audio")
    assert result["available"] is False
    assert result["text"] == ""
    assert "typing" in (result["reason"] or "").lower()


@pytest.mark.asyncio
async def test_speech_status_requires_auth(client):
    response = await client.get("/api/speech/status")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_speech_voices_requires_auth(client):
    response = await client.get("/api/speech/voices")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_speech_voices_empty_when_studio_is_off(client):
    email = f"voices-{uuid.uuid4().hex[:8]}@example.com"
    await client.post("/api/auth/signup", json={"email": email, "password": "password123"})
    response = await client.get("/api/speech/voices")
    assert response.status_code == 200
    assert response.json()["voices"] == []


@pytest.mark.asyncio
async def test_speech_status_and_transcribe_when_signed_in(client):
    email = f"stt-{uuid.uuid4().hex[:8]}@example.com"
    await client.post("/api/auth/signup", json={"email": email, "password": "password123"})
    status = await client.get("/api/speech/status")
    assert status.status_code == 200
    body = status.json()
    assert body["stt"] is False
    files = {"file": ("clip.webm", b"fake-bytes", "audio/webm")}
    transcribe = await client.post("/api/speech/transcribe", files=files)
    assert transcribe.status_code == 200
    payload = transcribe.json()
    assert payload["available"] is False
    assert payload["text"] == ""


@pytest.mark.asyncio
async def test_speak_never_autoplays(client):
    email = f"tts-{uuid.uuid4().hex[:8]}@example.com"
    await client.post("/api/auth/signup", json={"email": email, "password": "password123"})
    spoken = await client.post(
        "/api/speech/speak",
        json={"text": "Please call Tele-MANAS 14416.", "risk_level": "crisis"},
    )
    assert spoken.status_code == 200
    if spoken.headers.get("content-type", "").startswith("audio/"):
        assert spoken.headers.get("x-sahaya-autoplay") == "never"
        assert spoken.content
    else:
        body = spoken.json()
        assert body["available"] is False
        assert body["autoplay"] is False


@pytest.mark.asyncio
async def test_text_chat_works_while_speech_is_unavailable(client):
    email = f"stt-chat-{uuid.uuid4().hex[:8]}@example.com"
    await client.post("/api/auth/signup", json={"email": email, "password": "password123"})
    chat = await client.post("/api/chat", json={"message": "hello there, I had a long day"})
    assert chat.status_code == 200
    assert chat.json()["response"]
