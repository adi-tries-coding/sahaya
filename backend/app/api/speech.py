from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response

from app.api.deps import get_current_user
from app.models import User
from app.schemas import SpeakIn
from app.services.speech import TTS_UNAVAILABLE, SpeechProvider

router = APIRouter(prefix="/api/speech", tags=["speech"])
_provider = SpeechProvider()
MAX_AUDIO = 8 * 1024 * 1024


@router.get("/status")
async def speech_status(_user: User = Depends(get_current_user)):
    return _provider.status()


@router.get("/voices")
async def speech_voices(_user: User = Depends(get_current_user)):
    return {"voices": _provider.list_voices()}


@router.post("/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    language: str | None = None,
    _user: User = Depends(get_current_user),
):
    data = await file.read()
    if len(data) > MAX_AUDIO:
        raise HTTPException(status_code=400, detail="Audio is too large.")
    return _provider.transcribe(data, language)


@router.post("/speak")
async def speak(payload: SpeakIn, _user: User = Depends(get_current_user)):
    autoplay = "never"
    audio, media = _provider.synthesize(payload.text, payload.language or "en", payload.voice)
    if not audio:
        return {"available": False, "autoplay": False, "reason": TTS_UNAVAILABLE}
    return Response(
        content=audio,
        media_type=media or "audio/wav",
        headers={"X-Sahaya-Autoplay": autoplay},
    )
