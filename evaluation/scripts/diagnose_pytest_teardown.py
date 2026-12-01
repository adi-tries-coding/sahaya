"""Bounded pytest teardown diagnostic. Does not touch the API server on :8000."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run_pytest(args: list[str], timeout: float) -> dict:
    t0 = time.time()
    proc = subprocess.Popen(
        [sys.executable, "-m", "pytest", *args],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        out, _ = proc.communicate(timeout=timeout)
        return {
            "args": args,
            "returncode": proc.returncode,
            "elapsed_s": round(time.time() - t0, 3),
            "timed_out": False,
            "tail": (out or "")[-1500:],
        }
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
        return {
            "args": args,
            "returncode": None,
            "elapsed_s": round(time.time() - t0, 3),
            "timed_out": True,
            "tail": (out or "")[-1500:],
        }


def main() -> None:
    jobs = [
        (["tests/test_router.py", "-q", "--tb=line"], 40),
        (["tests/test_api.py::test_health", "-q", "--tb=line"], 40),
    ]
    print("# pytest teardown diagnostic")
    print()
    print("Does not stop a process listening on port 8000.")
    print()
    for args, timeout in jobs:
        row = run_pytest(args, timeout)
        print(f"## {' '.join(args)}")
        print(f"- timed_out: {row['timed_out']}")
        print(f"- returncode: {row['returncode']}")
        print(f"- elapsed_s: {row['elapsed_s']}")
        print("```")
        print(row["tail"].rstrip())
        print("```")
        print()


if __name__ == "__main__":
    main()
