from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.rate_limit import limiter
from backend.core.security import get_current_user
from backend.database.models import User
from backend.database.session import get_db
from backend.schemas.api import ChatRequest, ChatResponse, SourceOut
from backend.services.chat.pipeline import run_chat

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
@limiter.limit("20/minute")
async def chat(
    request: Request,
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    result = await run_chat(
        db,
        user,
        payload.message,
        payload.conversation_id,
        payload.language_override,
    )
    return ChatResponse(
        response=result.response,
        language=result.language,
        risk_level=result.risk_level,
        confidence=result.confidence,
        sources=[SourceOut(**item) for item in result.sources],
        suggested_tools=result.suggested_tools,
        disclaimer=result.disclaimer,
        conversation_id=result.conversation_id,
        message_id=result.message_id,
        live_data=result.live_data,
    )
