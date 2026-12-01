from fastapi import APIRouter

router = APIRouter(prefix="/api/tools", tags=["tools"])

TOOLS = [
    {
        "id": "breathing",
        "name": "Box breathing",
        "description": "Four-count inhale, hold, exhale, hold. A body-first way to slow arousal.",
    },
    {
        "id": "grounding",
        "name": "5-4-3-2-1 grounding",
        "description": "Name 5 things you see, 4 you feel, 3 you hear, 2 you smell, 1 you taste.",
    },
    {
        "id": "journaling",
        "name": "Private journal",
        "description": "Write without being diagnosed. Optional gentle reflection is not an assessment.",
    },
    {
        "id": "mood",
        "name": "Mood check-in",
        "description": "Track mood, stress, sleep, and energy as self-reflection, not a diagnosis.",
    },
    {
        "id": "sleep",
        "name": "Sleep hygiene",
        "description": "Keep a consistent wind-down, dim screens, and avoid late caffeine.",
    },
    {
        "id": "stress",
        "name": "Stress pause",
        "description": "Break a task into the next smallest step. Academic pressure is common, not a personal failure.",
    },
]


@router.get("")
async def list_tools():
    return {"tools": TOOLS}
