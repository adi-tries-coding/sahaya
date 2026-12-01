from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models import User
from app.schemas import TextIn
from app.services.chat.orchestrator import language_pipeline, safety

router = APIRouter(prefix="/api/safety", tags=["safety"])


@router.post("/check")
async def check(payload: TextIn, _user: User = Depends(get_current_user)):
    hub = language_pipeline().to_english_hub(payload.text)
    risk = safety().classify(payload.text, hub.english_text)
    return {
        "level": risk.level,
        "confidence": risk.confidence,
        "method": risk.method,
        "injection": risk.injection,
        "language": hub.language,
        "romanized": hub.romanized,
    }
