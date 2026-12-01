from fastapi import APIRouter

from backend.schemas.api import TextIn
from backend.services.language.pipeline import process_user_text
from backend.services.safety.hybrid import HybridSafetyProvider

router = APIRouter(prefix="/safety", tags=["safety"])


@router.post("/check")
async def check(payload: TextIn) -> dict:
    lang = process_user_text(payload.text)
    risk = HybridSafetyProvider().classify(lang.original, lang.english_text)
    return {
        "level": risk.level,
        "confidence": risk.confidence,
        "method": risk.method,
        "injection": risk.injection,
        "language": lang.language,
    }
