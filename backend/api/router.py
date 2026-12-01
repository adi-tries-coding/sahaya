from fastapi import APIRouter

from backend.api import auth, chat, feedback, health, journal, language, mood, resources, safety, tools

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(chat.router)
api_router.include_router(language.router)
api_router.include_router(language.alias_router)
api_router.include_router(safety.router)
api_router.include_router(resources.router)
api_router.include_router(journal.router)
api_router.include_router(mood.router)
api_router.include_router(tools.router)
api_router.include_router(feedback.router)
