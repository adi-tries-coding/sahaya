"""Run from repo root: python -m backend.main"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app, create_app  # noqa: E402, F401

__all__ = ["app", "create_app"]


if __name__ == "__main__":
    import os
    import uvicorn

    reload = os.getenv("SAHAYA_RELOAD", "0") == "1"
    options = {"host": "127.0.0.1", "port": 8000, "reload": reload}
    if reload:
        options["reload_dirs"] = [str(BACKEND_DIR)]
    uvicorn.run("app.main:app", **options)
