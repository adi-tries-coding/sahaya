from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.security import get_current_user
from backend.database.models import Feedback, User
from backend.database.session import get_db, new_uuid
from backend.schemas.api import FeedbackIn

router = APIRouter(tags=["feedback"])


@router.post("/feedback")
async def create_feedback(
    payload: FeedbackIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    db.add(
        Feedback(
            id=new_uuid(),
            user_id=user.id,
            message_id=payload.message_id,
            helpful=payload.helpful,
            reason=payload.reason or "",
        )
    )
    await db.commit()
    return {"ok": True}
