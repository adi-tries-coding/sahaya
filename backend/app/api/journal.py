from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.crypto import decrypt_text, encrypt_text
from app.db.session import get_db
from app.models import JournalEntry, User
from app.schemas import JournalIn

router = APIRouter(prefix="/api/journal", tags=["journal"])


@router.get("")
async def list_journal(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rows = await db.scalars(select(JournalEntry).where(JournalEntry.user_id == user.id).order_by(JournalEntry.created_at.desc()))
    return [
        {
            "id": r.id,
            "title": r.title,
            "body": decrypt_text(r.body_encrypted),
            "mood": r.mood,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("")
async def create_journal(payload: JournalIn, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    entry = JournalEntry(
        user_id=user.id,
        title=payload.title,
        body_encrypted=encrypt_text(payload.body),
        mood=payload.mood,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return {"id": entry.id, "title": entry.title, "body": payload.body, "mood": entry.mood}


@router.delete("/{entry_id}")
async def delete_journal(entry_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    row = await db.scalar(select(JournalEntry).where(JournalEntry.id == entry_id, JournalEntry.user_id == user.id))
    if not row:
        raise HTTPException(status_code=404, detail="Entry not found.")
    await db.delete(row)
    await db.commit()
    return {"ok": True}


@router.post("/{entry_id}/reflect")
async def reflect_journal(entry_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    row = await db.scalar(select(JournalEntry).where(JournalEntry.id == entry_id, JournalEntry.user_id == user.id))
    if not row:
        raise HTTPException(status_code=404, detail="Entry not found.")
    from app.core.crypto import decrypt_text
    from app.services.llm import EchoLLM, SYSTEM_PROMPT

    body = decrypt_text(row.body_encrypted)
    text = EchoLLM().generate(
        f"Offer a non-diagnostic reflection on this private journal: {body[:800]}",
        system=SYSTEM_PROMPT,
    ).text
    return {"reflection": text, "disclaimer": "This is a reflection aid, not a diagnosis."}
