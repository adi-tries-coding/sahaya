import asyncio
import os
import threading
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

os.environ["LLM_PROVIDER"] = "echo"
os.environ["APP_ENV"] = "test"
os.environ["EMBEDDING_PROVIDER"] = "hash"
os.environ["LOAD_ASR_WEIGHTS"] = "false"
os.environ["ASR_MODEL_PATH"] = ""
os.environ["LOAD_TTS"] = "false"
os.environ["VOICESTUDIO_ENABLED"] = "false"
os.environ["LOAD_INDIC_WEIGHTS"] = "false"
os.environ["GENERATION_PATH"] = "direct"
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault(
    "DATABASE_URL",
    f"sqlite+aiosqlite:///{(Path(__file__).resolve().parents[1] / 'backend' / 'data' / 'test.db').as_posix()}",
)

from app.core.config import get_settings
from app.db.session import dispose_engine, dispose_engine_sync, init_db
from app.main import create_app

get_settings.cache_clear()


@pytest.fixture(autouse=True)
async def _dispose_db_engine():
    yield
    await dispose_engine()


@pytest.fixture
async def client():
    await init_db()
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def pytest_sessionfinish(session, exitstatus):
    dispose_engine_sync()
    leftover = [
        f"{t.name}:{t.ident}:daemon={t.daemon}"
        for t in threading.enumerate()
        if t is not threading.main_thread() and t.is_alive()
    ]
    try:
        loop = asyncio.get_event_loop()
        pending = [str(task) for task in asyncio.all_tasks(loop)] if loop.is_running() else []
    except Exception:
        pending = []
    if leftover or pending:
        session.config._sahaya_teardown = {"threads": leftover, "tasks": pending}
