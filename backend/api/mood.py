from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.crypto import decrypt_text, encrypt_text
from backend.core.security import get_current_user
from backend.database.models import MoodEntry, User
from backend.database.session import get_db, new_uuid
from backend.schemas.api import MoodIn, MoodOut

router = APIRouter(prefix="/mood", tags=["mood"])


@router.post("", response_model=MoodOut)
async def create_mood(
    payload: MoodIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MoodOut:
    entry = MoodEntry(
        id=new_uuid(),
        user_id=user.id,
        mood=payload.mood,
        stress=payload.stress,
        sleep_hours=payload.sleep_hours,
        energy=payload.energy,
        notes_encrypted=encrypt_text(payload.notes or ""),
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return MoodOut(
        id=entry.id,
        mood=entry.mood,
        stress=entry.stress,
        sleep_hours=entry.sleep_hours,
        energy=entry.energy,
        notes=payload.notes or "",
        created_at=entry.created_at,
    )


@router.get("", response_model=list[MoodOut])
async def list_mood(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MoodOut]:
    result = await db.execute(
        select(MoodEntry).where(MoodEntry.user_id == user.id).order_by(MoodEntry.created_at.asc())
    )
    rows = list(result.scalars())
    return [
        MoodOut(
            id=row.id,
            mood=row.mood,
            stress=row.stress,
            sleep_hours=row.sleep_hours,
            energy=row.energy,
            notes=decrypt_text(row.notes_encrypted),
            created_at=row.created_at,
        )
        for row in rows
    ]
