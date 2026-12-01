from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.crypto import decrypt_text, encrypt_text
from app.db.session import get_db
from app.models import MoodEntry, User
from app.schemas import MoodIn

router = APIRouter(prefix="/api/mood", tags=["mood"])


@router.get("")
async def list_mood(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rows = await db.scalars(select(MoodEntry).where(MoodEntry.user_id == user.id).order_by(MoodEntry.created_at.asc()))
    return [
        {
            "id": r.id,
            "mood": r.mood,
            "stress": r.stress,
            "sleep_hours": r.sleep_hours,
            "energy": r.energy,
            "notes": decrypt_text(r.notes_encrypted) if r.notes_encrypted else "",
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("")
async def create_mood(payload: MoodIn, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    row = MoodEntry(
        user_id=user.id,
        mood=payload.mood,
        stress=payload.stress,
        sleep_hours=payload.sleep_hours,
        energy=payload.energy,
        notes_encrypted=encrypt_text(payload.notes or ""),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "mood": row.mood, "stress": row.stress, "sleep_hours": row.sleep_hours, "energy": row.energy}
