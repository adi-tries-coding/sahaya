from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Conversation, Feedback, Message, User
from app.schemas import FeedbackIn

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


@router.post("")
async def feedback(payload: FeedbackIn, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    message = await db.scalar(select(Message).where(Message.id == payload.message_id))
    if not message:
        raise HTTPException(status_code=404, detail="Message not found.")
    owned = await db.scalar(
        select(Conversation.id).where(
            Conversation.id == message.conversation_id,
            Conversation.user_id == user.id,
        )
    )
    if not owned:
        raise HTTPException(status_code=404, detail="Message not found.")
    row = Feedback(message_id=payload.message_id, helpful=payload.helpful, reason=payload.reason)
    db.add(row)
    await db.commit()
    return {"ok": True}
