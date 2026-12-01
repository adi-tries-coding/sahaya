"""Voice is optional and not in the MVP. Providers exist so STT/TTS can be added later."""

from typing import Protocol


class SpeechProvider(Protocol):
    def transcribe(self, audio_bytes: bytes, language: str | None = None) -> str: ...

    def synthesize(self, text: str, language: str) -> bytes: ...


class UnimplementedSpeechProvider:
    name = "stub"

    def transcribe(self, audio_bytes: bytes, language: str | None = None) -> str:
        raise NotImplementedError("Voice is not enabled in the MVP.")

    def synthesize(self, text: str, language: str) -> bytes:
        raise NotImplementedError("Voice is not enabled in the MVP.")
