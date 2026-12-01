from fastapi import APIRouter, HTTPException

from backend.core.yaml_store import load_crisis_resources, load_sources

router = APIRouter(tags=["resources"])


@router.get("/resources")
async def list_resources() -> dict:
    data = load_crisis_resources()
    return {"country": data.get("country"), "last_verified": data.get("last_verified"), "resources": data.get("resources", [])}


@router.get("/resources/{resource_id}")
async def get_resource(resource_id: str) -> dict:
    data = load_crisis_resources()
    for item in data.get("resources", []):
        if item.get("id") == resource_id:
            return item
    raise HTTPException(status_code=404, detail="Resource not found")


@router.get("/sources")
async def list_sources() -> dict:
    return load_sources()
