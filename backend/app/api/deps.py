from __future__ import annotations

from fastapi import Cookie, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.db.session import get_db
from app.models import User


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    sahaya_token: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
) -> User:
    token = sahaya_token
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
    if not token:
        raise HTTPException(status_code=401, detail="Please sign in.")
    payload = decode_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    user = await db.scalar(select(User).where(User.id == payload["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in.")
    return user
