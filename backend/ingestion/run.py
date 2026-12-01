"""Live knowledge ingestion. Run from backend/: python -m ingestion.run"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from ingestion.pipeline import run_ingestion  # noqa: E402


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    summary = run_ingestion()
    print(summary)


if __name__ == "__main__":
    main()
