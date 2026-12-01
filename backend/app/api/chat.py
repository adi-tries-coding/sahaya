import json

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas import ChatRequest
from app.services.chat import run_chat, stream_chat

router = APIRouter(prefix="/api", tags=["chat"])
log = logging.getLogger("sahaya.chat")


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    args = (
        db,
        user.id,
        payload.message,
        payload.conversation_id,
        payload.language or payload.language_override,
        user.preferred_language,
    )
    accept = (request.headers.get("accept") or "").lower()
    if "text/event-stream" in accept:
        async def events():
            try:
                async for event in stream_chat(*args):
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            except Exception:
                log.exception("chat stream failed")
                err = {
                    "type": "error",
                    "text": "Sahaya could not save that message. Send it again.",
                }
                yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    return await run_chat(*args)
