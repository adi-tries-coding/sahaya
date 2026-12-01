from fastapi import APIRouter, Request

from backend.core.config import get_settings
from backend.core.rate_limit import limiter
from backend.schemas.api import HealthOut

router = APIRouter(tags=["ops"])


@router.get("/health", response_model=HealthOut)
@limiter.exempt
async def health(request: Request) -> HealthOut:
    settings = get_settings()
    return HealthOut(status="ok", llm=settings.llm_model, vector_db=settings.vector_db)


@router.get("/version")
@limiter.exempt
async def version() -> dict:
    settings = get_settings()
    return {"name": settings.app_name, "version": settings.app_version}
