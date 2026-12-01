from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models import User
from app.schemas import TextIn, TranslateIn, TransliterateIn
from app.services.chat.orchestrator import language_pipeline
from app.services.language.catalog import LANGUAGES

router = APIRouter(prefix="/api", tags=["language"])


@router.get("/languages")
async def list_languages():
    return {
        "languages": [
            {
                "code": item.code,
                "name": item.name,
                "native_name": item.native_name,
                "script": item.script,
                "indictrans": item.flores,
            }
            for item in LANGUAGES
        ]
    }


@router.post("/language/detect")
async def detect(payload: TextIn, _user: User = Depends(get_current_user)):
    result = language_pipeline().lid.detect(payload.text)
    return {
        "language": result.language,
        "script": result.script,
        "romanized": result.romanized,
        "confidence": result.confidence,
    }


@router.post("/translate")
async def translate(payload: TranslateIn, _user: User = Depends(get_current_user)):
    text = language_pipeline().mt.translate(payload.text, payload.source, payload.target)
    return {"text": text, "source": payload.source, "target": payload.target}


@router.post("/transliterate")
async def transliterate(payload: TransliterateIn, _user: User = Depends(get_current_user)):
    pipe = language_pipeline()
    if payload.source_script == "roman":
        text = pipe.xlit.roman_to_native(payload.text, payload.lang)
    else:
        text = pipe.xlit.native_to_roman(payload.text, payload.lang)
    return {"text": text, "lang": payload.lang}
