"""Local speech adapters. Text chat does not depend on these.

Runtime never downloads weights. LOAD_ASR_WEIGHTS plus an existing ASR_MODEL_PATH
are required before faster-whisper is constructed. Listen uses the local
VoiceStudio app (OmniVoice) when it is open, with the reply language on the
request so English and Indic clips match the text. Piper, MMS, eSpeak, and
Windows SAPI stay as fallbacks.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from app.core.config import get_settings

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ESPEAK_VOICES = {
    "hi": "hi",
    "kn": "kn",
    "ta": "ta",
    "te": "te",
    "bn": "bn",
    "mr": "mr",
    "gu": "gu",
    "pa": "pa",
    "ur": "ur",
    "ml": "ml",
    "as": "as",
    "or": "or",
}
PIPER_VOICES = {
    "en": "en_US-lessac-medium",
    "hi": "hi_IN-priyamvada-medium",
    "ta": "ta_IN-ValluvarNeural-medium",
    "te": "te_IN-padmavathi-medium",
    "ml": "ml_IN-meera-medium",
}
MMS_MODELS = {
    "kn": "kan",
}

UNAVAILABLE = "Speech-to-text is not installed on this machine. You can keep typing."
TTS_UNAVAILABLE = "Speech playback is not installed on this machine."
WHISPER_LANG = {"en", "hi", "kn", "ta", "te", "ml", "mr", "bn", "gu", "pa", "ur", "as", "or"}


def _ensure_ffmpeg() -> None:
    if shutil.which("ffmpeg"):
        return
    root = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if not root.exists():
        return
    for binary in root.glob("Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"):
        os.environ["PATH"] = str(binary.parent) + os.pathsep + os.environ.get("PATH", "")
        return


def _model_ready(path: Path | None) -> bool:
    if not path or not path.exists():
        return False
    if path.is_file():
        return True
    return any(path.glob("model.bin")) or any(path.glob("*.bin")) or any(path.glob("model.safetensors"))


def _tts_package() -> bool:
    try:
        import pyttsx3  # noqa: F401
        return True
    except Exception:
        return False


def _piper_dir() -> Path:
    return Path(get_settings().tts_piper_dir)


def _piper_model(language: str) -> Path | None:
    lang = (language or "en").split("-")[0].lower()
    name = PIPER_VOICES.get(lang)
    if not name:
        return None
    folder = _piper_dir()
    onnx = folder / f"{name}.onnx"
    cfg = folder / f"{name}.onnx.json"
    if onnx.exists() and cfg.exists():
        return onnx
    return None


def _piper_bin() -> str | None:
    found = shutil.which("piper")
    if found:
        return found
    local = _piper_dir() / "piper" / "piper.exe"
    if local.exists():
        return str(local)
    return None


def _neural_ready() -> bool:
    if any(_piper_model(code) for code in PIPER_VOICES):
        return True
    return any(_mms_dir(code) for code in MMS_MODELS)


_piper_cache: dict[str, object] = {}


def _piper_synthesize(text: str, language: str) -> bytes:
    model = _piper_model(language)
    if not model:
        return b""
    spoken = text[:2000]
    loaded = _piper_cache.get(str(model))
    if loaded is None:
        try:
            from piper.voice import PiperVoice  # type: ignore

            loaded = PiperVoice.load(str(model))
            _piper_cache[str(model)] = loaded
        except Exception:
            loaded = False
            _piper_cache[str(model)] = loaded
    if loaded is not False and loaded is not None:
        handle = None
        path = ""
        try:
            import wave

            handle, path = tempfile.mkstemp(suffix=".wav")
            os.close(handle)
            handle = None
            with wave.open(path, "wb") as wav:
                loaded.synthesize(spoken, wav)
            data = Path(path).read_bytes()
            return data if len(data) > 44 else b""
        except Exception:
            pass
        finally:
            if handle is not None:
                os.close(handle)
            if path:
                Path(path).unlink(missing_ok=True)
    binary = _piper_bin()
    if not binary:
        return b""
    handle = None
    path = ""
    try:
        handle, path = tempfile.mkstemp(suffix=".wav")
        os.close(handle)
        handle = None
        result = subprocess.run(
            [binary, "--model", str(model), "--output_file", path],
            input=spoken.encode("utf-8"),
            capture_output=True,
            timeout=40,
            creationflags=CREATE_NO_WINDOW,
            cwd=str(Path(binary).parent),
        )
        if result.returncode != 0:
            return b""
        data = Path(path).read_bytes()
        return data if len(data) > 44 else b""
    except Exception:
        return b""
    finally:
        if handle is not None:
            os.close(handle)
        if path:
            Path(path).unlink(missing_ok=True)


def _mms_dir(language: str) -> Path | None:
    lang = (language or "").split("-")[0].lower()
    iso = MMS_MODELS.get(lang)
    if not iso:
        return None
    folder = _piper_dir() / "mms" / iso
    if (folder / "config.json").exists():
        return folder
    return None


_mms_cache: dict[str, tuple[object, object]] = {}


def _mms_synthesize(text: str, language: str) -> bytes:
    folder = _mms_dir(language)
    if not folder:
        return b""
    key = str(folder)
    packed = _mms_cache.get(key)
    if packed is None:
        try:
            import torch
            from transformers import AutoTokenizer, VitsModel  # type: ignore

            tokenizer = AutoTokenizer.from_pretrained(str(folder), local_files_only=True)
            model = VitsModel.from_pretrained(str(folder), local_files_only=True)
            model.eval()
            packed = (tokenizer, model)
            _mms_cache[key] = packed
        except Exception:
            return b""
    tokenizer, model = packed
    try:
        import numpy as np
        import torch
        import wave

        spoken = text[:400].strip()
        if not spoken:
            return b""
        inputs = tokenizer(spoken, return_tensors="pt")
        with torch.inference_mode():
            wave_out = model(**inputs).waveform
        audio = wave_out.squeeze().detach().cpu().numpy()
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        if peak > 1:
            audio = audio / peak
        pcm = (audio * 32767.0).clip(-32768, 32767).astype(np.int16)
        rate = int(getattr(model.config, "sampling_rate", 16000) or 16000)
        handle, path = tempfile.mkstemp(suffix=".wav")
        os.close(handle)
        try:
            with wave.open(path, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(rate)
                wav.writeframes(pcm.tobytes())
            data = Path(path).read_bytes()
            return data if len(data) > 44 else b""
        finally:
            Path(path).unlink(missing_ok=True)
    except Exception:
        return b""


def _espeak_bin() -> str | None:
    for name in ("espeak-ng", "espeak"):
        found = shutil.which(name)
        if found:
            return found
    for path in (
        Path(r"C:\Program Files\eSpeak NG\espeak-ng.exe"),
        Path(r"C:\Program Files (x86)\eSpeak NG\espeak-ng.exe"),
    ):
        if path.exists():
            return str(path)
    return None


def _espeak_synthesize(text: str, language: str) -> bytes:
    lang = (language or "en").split("-")[0].lower()
    voice = ESPEAK_VOICES.get(lang)
    binary = _espeak_bin()
    if not voice or not binary:
        return b""
    handle = None
    path = ""
    text_path = ""
    try:
        handle, path = tempfile.mkstemp(suffix=".wav")
        os.close(handle)
        handle = None
        text_handle, text_path = tempfile.mkstemp(suffix=".txt")
        os.write(text_handle, text[:2000].encode("utf-8"))
        os.close(text_handle)
        result = subprocess.run(
            [binary, "-v", voice, "-w", path, "-f", text_path],
            capture_output=True,
            timeout=20,
            creationflags=CREATE_NO_WINDOW,
        )
        if result.returncode != 0:
            return b""
        data = Path(path).read_bytes()
        return data if len(data) > 44 else b""
    except Exception:
        return b""
    finally:
        if handle is not None:
            os.close(handle)
        if path:
            Path(path).unlink(missing_ok=True)
        if text_path:
            Path(text_path).unlink(missing_ok=True)


def _is_english(language: str | None) -> bool:
    return (language or "en").split("-")[0].lower() == "en"


_voicestudio_down_until = 0.0
_voicestudio_ready_until = 0.0
_voicestudio_ready_cached = False
_voice_catalog: tuple[float, list[dict]] = (0.0, [])
_VOICE_CATALOG_TTL = 60.0


def _iso_lang(language: str | None) -> str:
    return (language or "en").split("-")[0].lower() or "en"


def _default_studio_voice() -> str:
    return get_settings().voicestudio_voice or "demo0001"


def _voicestudio_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    key = (get_settings().voicestudio_api_key or "").strip()
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _fetch_voicestudio_json(path: str, timeout: float = 3.0):
    import httpx

    url = get_settings().voicestudio_base_url.rstrip("/") + path
    response = httpx.get(url, headers=_voicestudio_headers(), timeout=timeout)
    if response.status_code >= 400:
        return None
    return response.json()


def _add_voice(rows: list[dict], seen_ids: set[str], seen_names: set[str], item: dict) -> None:
    voice_id = str(item.get("id") or "").strip()
    name = str(item.get("name") or "").strip()
    if not voice_id or not name:
        return
    key = name.lower()
    if voice_id in seen_ids or key in seen_names:
        return
    seen_ids.add(voice_id)
    seen_names.add(key)
    rows.append(item)


def _load_voicestudio_voices() -> list[dict]:
    global _voice_catalog
    cached_at, cached = _voice_catalog
    if cached and time.monotonic() - cached_at < _VOICE_CATALOG_TTL:
        return cached
    if not _voicestudio_ready():
        return cached
    rows: list[dict] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    default_voice = _default_studio_voice()
    try:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=3) as pool:
            profiles_f = pool.submit(_fetch_voicestudio_json, "/profiles")
            personalities_f = pool.submit(_fetch_voicestudio_json, "/personalities")
            archetypes_f = pool.submit(_fetch_voicestudio_json, "/archetypes?featured=true&limit=60")
            profiles = profiles_f.result() or []
            personalities = personalities_f.result() or []
            archetypes = archetypes_f.result() or {}
        if isinstance(profiles, dict):
            profiles = profiles.get("profiles") or profiles.get("items") or []
        for item in profiles:
            _add_voice(
                rows,
                seen_ids,
                seen_names,
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "group": "cloned",
                    "language": item.get("language"),
                    "voice": item.get("id"),
                    "instruct": None,
                },
            )
        if isinstance(personalities, dict):
            personalities = personalities.get("personalities") or personalities.get("items") or []
        for item in personalities:
            _add_voice(
                rows,
                seen_ids,
                seen_names,
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "group": "designed",
                    "language": item.get("language"),
                    "voice": default_voice,
                    "instruct": (item.get("instruct") or "").strip() or None,
                },
            )
        items = archetypes.get("items") if isinstance(archetypes, dict) else archetypes
        for item in items or []:
            _add_voice(
                rows,
                seen_ids,
                seen_names,
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "group": "designed",
                    "language": item.get("language"),
                    "voice": default_voice,
                    "instruct": (item.get("instruct") or "").strip() or None,
                },
            )
    except Exception:
        return cached
    _voice_catalog = (time.monotonic(), rows)
    return rows


def list_voicestudio_voices() -> list[dict]:
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "group": item.get("group") or "designed",
            "language": item.get("language"),
        }
        for item in _load_voicestudio_voices()
        if item.get("id") and item.get("name")
    ]


def _resolve_studio_voice(voice_id: str | None) -> dict:
    chosen = (voice_id or "").strip()
    default_voice = _default_studio_voice()
    for item in _load_voicestudio_voices():
        if item.get("id") == chosen:
            return item
    if chosen:
        return {
            "id": chosen,
            "name": chosen,
            "group": "cloned",
            "voice": chosen,
            "instruct": None,
        }
    return {
        "id": default_voice,
        "name": default_voice,
        "group": "cloned",
        "voice": default_voice,
        "instruct": None,
    }


def _voicestudio_payload(text: str, language: str, voice: str | None = None) -> dict:
    settings = get_settings()
    option = _resolve_studio_voice(voice)
    payload = {
        "model": settings.voicestudio_model or "omnivoice",
        "voice": option.get("voice") or _default_studio_voice(),
        "input": text[:2000],
        "language": _iso_lang(language),
        "response_format": "wav",
        "speed": 1.0,
    }
    instruct = option.get("instruct")
    if instruct:
        payload["instruct"] = instruct
    return payload


def _mark_voicestudio_down(seconds: float = 15.0) -> None:
    global _voicestudio_down_until, _voicestudio_ready_until, _voicestudio_ready_cached
    _voicestudio_down_until = time.monotonic() + seconds
    _voicestudio_ready_until = 0.0
    _voicestudio_ready_cached = False


def _voicestudio_ready() -> bool:
    global _voicestudio_ready_until, _voicestudio_ready_cached
    settings = get_settings()
    if not settings.voicestudio_enabled:
        return False
    now = time.monotonic()
    if now < _voicestudio_down_until:
        return False
    if now < _voicestudio_ready_until:
        return _voicestudio_ready_cached
    try:
        import httpx

        url = settings.voicestudio_base_url.rstrip("/") + "/health"
        response = httpx.get(url, timeout=0.8)
        ok = response.status_code < 500
        _voicestudio_ready_cached = ok
        _voicestudio_ready_until = now + (8.0 if ok else 0.0)
        if not ok:
            _mark_voicestudio_down()
        return ok
    except Exception:
        _mark_voicestudio_down()
        return False


def _voicestudio_synthesize(text: str, language: str, voice: str | None = None) -> tuple[bytes, str] | None:
    """Clip from the local VoiceStudio OmniVoice engine. None when it is closed or errors."""
    settings = get_settings()
    if not settings.voicestudio_enabled or not _voicestudio_ready():
        return None
    url = settings.voicestudio_base_url.rstrip("/") + "/v1/audio/speech"
    headers = _voicestudio_headers()
    payload = _voicestudio_payload(text, language, voice)
    timeout = max(8.0, float(settings.voicestudio_timeout_seconds or 120.0))
    try:
        import httpx

        with httpx.Client(timeout=httpx.Timeout(timeout, connect=2.0)) as client:
            response = client.post(url, json=payload, headers=headers)
            if response.status_code == 400 and payload.get("response_format") == "wav":
                payload["response_format"] = "mp3"
                response = client.post(url, json=payload, headers=headers)
        if response.status_code >= 400 or not response.content:
            return None
        media = (response.headers.get("content-type") or "").split(";")[0].strip().lower()
        if not media.startswith("audio/"):
            if response.content[:4] == b"RIFF":
                media = "audio/wav"
            elif payload.get("response_format") == "mp3":
                media = "audio/mpeg"
            else:
                return None
        return response.content, media
    except Exception as exc:
        if exc.__class__.__name__ in {"ConnectError", "ConnectTimeout"}:
            _mark_voicestudio_down()
        return None


class SpeechProvider:
    def __init__(self) -> None:
        self._whisper = None

    def status(self) -> dict:
        settings = get_settings()
        package = False
        try:
            import faster_whisper  # noqa: F401
            package = True
        except Exception:
            package = False
        path = Path(settings.asr_model_path) if settings.asr_model_path else None
        local = _model_ready(path)
        stt = bool(package and settings.load_asr_weights and local)
        studio = _voicestudio_ready()
        tts = bool(
            (
                settings.load_tts
                and (_tts_package() or bool(_espeak_bin()) or _neural_ready())
            )
            or studio
        )
        reason = None
        if not stt:
            reason = UNAVAILABLE
        engine = None
        if studio:
            engine = "voicestudio"
        elif settings.load_tts and _piper_model("en"):
            engine = "piper"
        elif tts:
            engine = "sapi"
        return {
            "stt": stt,
            "tts": tts,
            "english_tts": engine,
            "package": package,
            "load_asr_weights": settings.load_asr_weights,
            "local_model": local,
            "reason": reason,
            "autoplay": False,
        }

    def _load_whisper(self):
        if self._whisper is not None:
            return self._whisper
        from faster_whisper import WhisperModel  # type: ignore

        _ensure_ffmpeg()
        settings = get_settings()
        self._whisper = WhisperModel(
            settings.asr_model_path,
            device="cpu",
            compute_type="int8",
            local_files_only=True,
        )
        return self._whisper

    def transcribe(self, audio_bytes: bytes, language: str | None = None) -> dict:
        info = self.status()
        if not info["stt"]:
            return {"text": "", "available": False, "reason": info["reason"] or UNAVAILABLE}
        if not audio_bytes:
            return {"text": "", "available": True, "reason": "empty audio"}
        handle = None
        path = ""
        try:
            model = self._load_whisper()
            handle, path = tempfile.mkstemp(suffix=".webm")
            os.write(handle, audio_bytes)
            os.close(handle)
            handle = None
            lang = (language or "").split("-")[0].lower()
            whisper_lang = lang if lang in WHISPER_LANG else None
            segments, _info = model.transcribe(path, language=whisper_lang)
            text = " ".join(str(getattr(item, "text", "") or "") for item in segments).strip()
        except Exception:
            return {"text": "", "available": False, "reason": UNAVAILABLE}
        finally:
            if handle is not None:
                os.close(handle)
            if path:
                Path(path).unlink(missing_ok=True)
        return {"text": text, "available": True, "reason": None}

    def list_voices(self) -> list[dict]:
        if not _voicestudio_ready():
            return []
        return list_voicestudio_voices()

    def synthesize(self, text: str, language: str = "en", voice: str | None = None) -> tuple[bytes, str]:
        spoken = (text or "").strip()
        if not spoken:
            return b"", ""
        settings = get_settings()
        studio = _voicestudio_synthesize(spoken, language, voice)
        if studio and studio[0]:
            return studio
        if settings.load_tts:
            clip = _piper_synthesize(spoken, language)
            if clip:
                return clip, "audio/wav"
            clip = _mms_synthesize(spoken, language)
            if clip:
                return clip, "audio/wav"
            if not _is_english(language):
                clip = _espeak_synthesize(spoken, language)
                if clip:
                    return clip, "audio/wav"
        if not (_tts_package() and settings.load_tts):
            return b"", ""
        try:
            import pyttsx3
        except Exception:
            return b"", ""
        handle = None
        path = ""
        try:
            engine = pyttsx3.init()
            matched = _select_voice(engine, language)
            if not matched and not _is_english(language):
                return b"", ""
            handle, path = tempfile.mkstemp(suffix=".wav")
            os.close(handle)
            handle = None
            engine.save_to_file(spoken[:2000], path)
            engine.runAndWait()
            engine.stop()
            return Path(path).read_bytes(), "audio/wav"
        except Exception:
            return b"", ""
        finally:
            if handle is not None:
                os.close(handle)
            if path:
                Path(path).unlink(missing_ok=True)


def _select_voice(engine, language: str) -> bool:
    lang = (language or "en").split("-")[0].lower()
    needles = {
        "hi": ("hindi", "hi-in", "hi_in", "hemant", "kalpana", "devanagari"),
        "kn": ("kannada", "kn-in", "kn_in"),
        "ta": ("tamil", "ta-in", "ta_in"),
        "te": ("telugu", "te-in", "te_in"),
        "bn": ("bengali", "bangla", "bn-in", "bn_in"),
        "mr": ("marathi", "mr-in", "mr_in"),
        "gu": ("gujarati", "gu-in", "gu_in"),
        "pa": ("punjabi", "panjabi", "pa-in", "pa_in"),
        "ur": ("urdu", "ur-in", "ur_in"),
        "ml": ("malayalam", "ml-in", "ml_in"),
        "en": ("english", "en-us", "en-in", "en-gb", "en_us", "en_in"),
    }.get(lang, (lang,))
    try:
        voices = engine.getProperty("voices") or []
    except Exception:
        return False
    ranked: list[tuple[int, object]] = []
    for voice in voices:
        blob = f"{getattr(voice, 'id', '')} {getattr(voice, 'name', '')}".lower()
        langs = getattr(voice, "languages", None) or []
        lang_blob = " ".join(str(item).lower() for item in langs)
        haystack = f"{blob} {lang_blob}"
        score = 0
        if f"{lang}-" in haystack or f"{lang}_" in haystack or f"-{lang}" in haystack:
            score += 2
        if any(item in haystack for item in needles):
            score += 3
        if score:
            ranked.append((score, voice))
    if not ranked:
        return False
    ranked.sort(key=lambda item: item[0], reverse=True)
    engine.setProperty("voice", ranked[0][1].id)
    return True
