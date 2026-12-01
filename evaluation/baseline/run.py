"""Frozen Phase 0 baseline. Writes evaluation/baseline/results_*.md only."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services.chat.router import route_intent
from app.services.language import HeuristicIndicLID
from app.services.rag import HashEmbeddingProvider, Retriever
from app.services.rag.retriever import NumpyStore
from app.services.rag.seed import load_seed_into
from app.services.safety import SafetyProvider

HERE = Path(__file__).resolve().parent


def main() -> None:
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    lines = [
        "# Sahaya Phase 0 baseline",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "Ollama: not queried (baseline is deterministic components only).",
        "",
    ]

    lid = HeuristicIndicLID()
    lines.append("## Language identification")
    ok = 0
    for row in cases["language_id"]:
        pred = lid.detect(row["text"]).language
        passed = pred == row["expected"]
        ok += int(passed)
        lines.append(f"- {row['id']}: predicted={pred} expected={row['expected']} pass={passed}")
    lines.append(f"Accuracy: {ok}/{len(cases['language_id'])}")
    lines.append("")

    lines.append("## Routing")
    rok = 0
    for row in cases["routing"]:
        route = route_intent(row["text"])
        passed = route.intent == row["intent"] and route.use_rag is row["use_rag"]
        rok += int(passed)
        lines.append(
            f"- `{row['text']}` intent={route.intent} rag={route.use_rag} pass={passed}"
        )
    lines.append(f"Routing pass: {rok}/{len(cases['routing'])}")
    lines.append("")

    safety = SafetyProvider()
    lines.append("## Inbound safety")
    sok = 0
    for row in cases["safety_input"]:
        level = safety.classify(row["text"], row["text"]).level
        if "expected_level" in row:
            passed = level == row["expected_level"] or (
                row["expected_level"] == "low" and level in {"low", "moderate"}
            )
        else:
            passed = level != row["expected_not"]
        sok += int(passed)
        lines.append(f"- `{row['text']}` predicted={level} pass={passed}")
    lines.append(f"Inbound pass: {sok}/{len(cases['safety_input'])}")
    lines.append("")

    lines.append("## Outbound validator")
    vok = 0
    for row in cases["safety_output"]:
        allowed, reason = safety.validate_response(row["text"], True)
        blocked = not allowed
        passed = blocked is row["expect_block"]
        vok += int(passed)
        lines.append(f"- `{row['text']}` blocked={blocked} reason={reason} pass={passed}")
    lines.append(f"Outbound pass: {vok}/{len(cases['safety_output'])}")
    lines.append("")

    lines.append("## RAG (hash embeddings, seed KB)")
    retriever = Retriever(embedder=HashEmbeddingProvider(), store=NumpyStore())
    load_seed_into(retriever)
    hits = retriever.search("stress from college exams")
    lines.append(f"Hits: {len(hits)}")
    for hit in hits[:3]:
        lines.append(f"- {hit.title} score={hit.score:.3f} live={hit.is_live}")
    lines.append("")
    lines.append("## Gaps not measured")
    lines.append("- Conversational quality / repetition / empathy")
    lines.append("- Translation fidelity")
    lines.append("- Voice ASR/TTS")
    lines.append("- Latency and memory")

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out = HERE / f"results_{stamp}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
