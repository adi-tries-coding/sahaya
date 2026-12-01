from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.rate_limit import limiter
from backend.core.security import create_access_token, get_current_user, hash_password, verify_password
from backend.database.models import User
from backend.database.session import get_db, new_uuid
from backend.schemas.api import LoginRequest, SignupRequest, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,  # type: ignore[arg-type]
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post("/signup", response_model=UserOut)
@limiter.limit("10/minute")
async def signup(
    request: Request,
    payload: SignupRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(
        id=new_uuid(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        language_preference=payload.language,
    )
    db.add(user)
    await db.commit()
    _set_cookie(response, create_access_token(user.id))
    return UserOut(
        id=user.id,
        email=user.email,
        language_preference=user.language_preference,
        long_term_memory_opt_in=user.long_term_memory_opt_in,
    )


@router.post("/login", response_model=UserOut)
@limiter.limit("10/minute")
async def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    _set_cookie(response, create_access_token(user.id))
    return UserOut(
        id=user.id,
        email=user.email,
        language_preference=user.language_preference,
        long_term_memory_opt_in=user.long_term_memory_opt_in,
    )


@router.post("/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie(get_settings().cookie_name, path="/")
    return {"ok": True}


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        language_preference=user.language_preference,
        long_term_memory_opt_in=user.long_term_memory_opt_in,
    )
