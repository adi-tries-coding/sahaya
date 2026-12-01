from fastapi import APIRouter

router = APIRouter(prefix="/tools", tags=["tools"])

TOOLS = [
    {
        "id": "breathing",
        "name": "Breathing timer",
        "description": "In for 4, hold 2, out for 6. A self-regulation exercise, not a treatment.",
    },
    {
        "id": "grounding",
        "name": "5-4-3-2-1 grounding",
        "description": "Name five things you see, four you can touch, three you hear, two you smell, one you taste.",
    },
    {
        "id": "journal",
        "name": "Private journal",
        "description": "Write privately. Optional AI reflection is not a diagnosis.",
    },
    {
        "id": "mood",
        "name": "Mood check-in",
        "description": "Track mood, stress, sleep, and energy for self-reflection only.",
    },
    {
        "id": "sleep",
        "name": "Sleep hygiene",
        "description": "Public-health style sleep habits. Not a prescription.",
    },
]


@router.get("")
async def list_tools() -> dict:
    return {"tools": TOOLS}
