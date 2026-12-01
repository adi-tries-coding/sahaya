from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import User
from app.schemas import LoginRequest, SignupRequest, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])
COOKIE = "sahaya_token"


def set_auth_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def signup(payload: SignupRequest, response: Response, db: AsyncSession = Depends(get_db)):
    existing = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    password_hash = await asyncio.to_thread(hash_password, payload.password)
    user = User(
        email=payload.email.lower(),
        password_hash=password_hash,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    set_auth_cookie(response, create_access_token(user.id))
    return UserOut(
        id=user.id,
        email=user.email,
        preferred_language=user.preferred_language,
        long_term_memory_opt_in=user.long_term_memory_opt_in,
    )


@router.post("/login", response_model=UserOut)
async def login(payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == payload.email.lower()))
    password_ok = False
    if user:
        password_ok = await asyncio.to_thread(verify_password, payload.password, user.password_hash)
    if not user or not password_ok:
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    set_auth_cookie(response, create_access_token(user.id))
    return UserOut(
        id=user.id,
        email=user.email,
        preferred_language=user.preferred_language,
        long_term_memory_opt_in=user.long_term_memory_opt_in,
    )


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return UserOut(
        id=user.id,
        email=user.email,
        preferred_language=user.preferred_language,
        long_term_memory_opt_in=user.long_term_memory_opt_in,
    )
