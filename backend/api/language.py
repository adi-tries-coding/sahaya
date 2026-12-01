from fastapi import APIRouter

from backend.schemas.api import TextIn, TranslateIn, TransliterateIn
from backend.services.language.pipeline import get_language_stack, process_user_text

router = APIRouter(prefix="/language", tags=["language"])
alias_router = APIRouter(tags=["language"])


@router.post("/detect")
async def detect(payload: TextIn) -> dict:
    result = process_user_text(payload.text)
    return {
        "language": result.language,
        "script": result.script,
        "romanized": result.romanized,
        "confidence": result.confidence,
        "native_text": result.native_text,
        "english_text": result.english_text,
        "provider": result.provider,
        "mixed": result.mixed,
    }


@router.post("/translate")
async def translate(payload: TranslateIn) -> dict:
    _, _, mt = get_language_stack()
    return {"text": mt.translate(payload.text, payload.source, payload.target)}


@router.post("/transliterate")
async def transliterate(payload: TransliterateIn) -> dict:
    _, xlit, _ = get_language_stack()
    if payload.direction == "indic_to_roman":
        text = xlit.indic_to_roman(payload.text, payload.lang)
    else:
        text = xlit.roman_to_indic(payload.text, payload.lang)
    return {"text": text}


@alias_router.post("/translate")
async def translate_alias(payload: TranslateIn) -> dict:
    return await translate(payload)


@alias_router.post("/transliterate")
async def transliterate_alias(payload: TransliterateIn) -> dict:
    return await transliterate(payload)
