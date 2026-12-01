from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.crypto import decrypt_text, encrypt_text
from backend.core.security import get_current_user
from backend.database.models import JournalEntry, User
from backend.database.session import get_db, new_uuid
from backend.schemas.api import JournalIn, JournalOut
from backend.services.llm.template import TemplateLLMProvider
from backend.services.llm.base import LLMRequest

router = APIRouter(prefix="/journal", tags=["journal"])


@router.post("", response_model=JournalOut)
async def create_journal(
    payload: JournalIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JournalOut:
    entry = JournalEntry(
        id=new_uuid(),
        user_id=user.id,
        title=payload.title,
        body_encrypted=encrypt_text(payload.body),
        mood=payload.mood,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return JournalOut(
        id=entry.id,
        title=entry.title,
        body=payload.body,
        mood=entry.mood,
        created_at=entry.created_at,
    )


@router.get("", response_model=list[JournalOut])
async def list_journal(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[JournalOut]:
    result = await db.execute(
        select(JournalEntry).where(JournalEntry.user_id == user.id).order_by(JournalEntry.created_at.desc())
    )
    rows = list(result.scalars())
    return [
        JournalOut(
            id=row.id,
            title=row.title,
            body=decrypt_text(row.body_encrypted),
            mood=row.mood,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.delete("/{entry_id}")
async def delete_journal(
    entry_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(JournalEntry).where(JournalEntry.id == entry_id, JournalEntry.user_id == user.id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    await db.delete(row)
    await db.commit()
    return {"ok": True}


@router.post("/{entry_id}/reflect")
async def reflect_journal(
    entry_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(JournalEntry).where(JournalEntry.id == entry_id, JournalEntry.user_id == user.id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    body = decrypt_text(row.body_encrypted)
    text = TemplateLLMProvider().generate(
        LLMRequest(
            user_english=f"Offer a non-diagnostic reflection on this private journal: {body[:800]}",
            retrieved="",
            risk_level="low",
            history=[],
        )
    )
    return {"reflection": text, "disclaimer": "This is a reflection aid, not a diagnosis."}
