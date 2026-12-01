from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter(tags=["ops"])


@router.get("/api/health")
async def health():
    return {"status": "ok"}


@router.get("/api/metrics")
async def metrics():
    settings = get_settings()
    return {
        "status": "ok",
        "llm_model": settings.llm_model,
        "rag_top_k": settings.rag_top_k,
        "debug_pipeline": settings.debug_pipeline,
    }


@router.get("/api/version")
async def version():
    settings = get_settings()
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "llm_model": settings.llm_model,
        "positioning": "mental health support and information assistant",
    }
