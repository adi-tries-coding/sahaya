from pathlib import Path

import yaml
from fastapi import APIRouter, HTTPException

from app.core.config import get_settings

router = APIRouter(prefix="/api", tags=["resources"])


def _crisis():
    with Path(get_settings().crisis_resources_path).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def _sources():
    with Path(get_settings().sources_path).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


@router.get("/resources")
async def resources():
    data = _crisis()
    return {
        "disclaimer": data.get("disclaimer"),
        "country": data.get("country"),
        "last_verified": data.get("last_verified"),
        "resources": data.get("resources", []),
    }


@router.get("/resources/{resource_id}")
async def resource(resource_id: str):
    data = _crisis()
    for item in data.get("resources", []):
        if item["id"] == resource_id:
            return item
    raise HTTPException(status_code=404, detail="Resource not found.")


@router.get("/sources")
async def sources():
    data = _sources()
    return {"sources": data.get("sources", [])}
