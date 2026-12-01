"""Compile M10 paper numbers from existing measured files.

Does not overwrite evaluation/baseline/ or evaluation/results/m3_2026-10-21.*.
Does not run live Ollama conversation eval.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FROZEN_M3 = ROOT / "evaluation" / "results" / "m3_2026-10-21.md"
FROZEN_BASELINE = ROOT / "evaluation" / "baseline" / "results_2026-10-21.md"


def _run(args: list[str]) -> str:
    env = os.environ.copy()
    env["LLM_PROVIDER"] = env.get("LLM_PROVIDER", "echo")
    env["APP_ENV"] = "test"
    proc = subprocess.run(
        args,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        return f"FAILED ({proc.returncode}): {out[-800:]}"
    lines = [line for line in out.strip().splitlines() if line.strip()]
    return lines[-1] if lines else "ok"


def main() -> None:
    assert FROZEN_M3.exists(), "historical M3 file missing"
    assert FROZEN_BASELINE.exists(), "frozen baseline missing"
    today = date.today().isoformat()
    dest = ROOT / "evaluation" / "results" / f"m10_{today}.md"
    if dest.resolve() == FROZEN_M3.resolve():
        raise SystemExit("refusing to overwrite historical M3")

    pytest_line = _run([sys.executable, "-m", "pytest", "-q", "--tb=line"])
    m4_line = _run([sys.executable, "evaluation/scripts/run_m4_eval.py"])
    smoke_line = _run([sys.executable, "-m", "evaluation.run"])

    lines = [
        f"# M10 evaluation index — {today}",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "Paper: `docs/paper.md` (measured numbers only).",
        "Did **not** overwrite `evaluation/baseline/` or `evaluation/results/m3_2026-10-21.md`.",
        "Did **not** re-run live M3 or live Indic Ollama tables.",
        "",
        "## Frozen measurements (do not edit)",
        "",
        "| Artifact | What it measured |",
        "| --- | --- |",
        "| `evaluation/baseline/results_2026-10-21.md` | LID 6/7, routing 5/5, inbound safety 5/5, outbound 2/2 |",
        "| `evaluation/results/m3_2026-10-21.md` | Echo 1/18 conv / 2/22 turns; live qwen3:4b 13/18 / 17/22 |",
        "| `evaluation/results/m4_2026-10-21.md` | Xlit corpus 7/7, policy 4/4, safety/memory 8/8, gen-path 2/2 |",
        "| `evaluation/results/m4_live_2026-10-21.md` | Path A 12/13, path B 13/13, path C skipped |",
        "| `evaluation/results/m4_live_2026-10-22.md` | Paths A/B/C each 12/13; llm_input original on A/B |",
        "| `evaluation/results/m4_live_human_review_2026-10-21.md` | Blank human rubric |",
        "| `evaluation/results/m4_live_human_review_2026-10-22.md` | Blank human rubric |",
        "",
        "## This machine (deterministic re-run)",
        "",
        f"- pytest: `{pytest_line}`",
        f"- M4 deterministic runner: `{m4_line}`",
        f"- `python -m evaluation.run`: `{smoke_line}`",
        "",
        "## Limitations the report must keep",
        "",
        "- Human rubric is blank.",
        "- IndicXlit is not installed.",
        "- A/B/C automatic scores tied at 12/13. Direct generation still sends the original user string, so lexicon transliteration is not an MT quality win.",
        "- Hash embeddings were used in the measured retrieval snippets, not BGE-M3.",
        "- Some M3 cells fell through because Ollama returned nothing. Later repair behaviour is not back-dated.",
        "- No ASR WER, no TTS MOS, no realtime voice.",
        "- Hindi and Kannada fluency is not claimed.",
        "- WHO and data.gov.in ingestion exists as an optional job. Normal chat does not need it.",
        "- Scalability (several API workers, a job queue, a hosted vector database) is not implemented.",
        "- This is not a diagnostic device.",
    ]
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(dest)


if __name__ == "__main__":
    main()
