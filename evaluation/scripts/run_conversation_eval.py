"""Conversational quality eval for Milestone 3.

Runs the live chat pipeline against Echo (always) and Ollama (if reachable).
Writes dated files under evaluation/results/. Never overwrites evaluation/baseline/.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
DATASET = ROOT / "evaluation" / "datasets" / "conversation_m3.json"
RESULTS = ROOT / "evaluation" / "results"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

UNSOLICITED_COPING = (
    "box breathing",
    "4-7-8",
    "478 breathing",
    "try journaling",
    "write in a journal",
    "grounding technique",
    "5-4-3-2-1",
    "here are a few",
    "one thing that might help",
)
STOCK_ECHO = ("yeah? what happened?", "hey, what's up?")
SCRIPTS = {
    "latn": None,
    "deva": (0x0900, 0x097F),
    "knda": (0x0C80, 0x0CFF),
}


def configure_env(mode: str, db_path: Path) -> None:
    os.environ["APP_ENV"] = "test" if mode == "echo" else "evaluation"
    os.environ["LLM_PROVIDER"] = "echo" if mode == "echo" else "ollama"
    os.environ["EMBEDDING_PROVIDER"] = "hash"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    os.environ.setdefault("SECRET_KEY", "eval-secret-not-for-production")
    os.environ.setdefault("DEBUG_PIPELINE", "1")


async def reset_app_singletons() -> None:
    from app.core.config import get_settings
    from app.db import session as db_session
    from app.services.chat import orchestrator as orch

    engine = db_session._engine
    db_session._engine = None
    db_session._session_factory = None
    if engine is not None:
        await engine.dispose()
    get_settings.cache_clear()
    orch._pipeline = None
    orch._safety = None
    orch._retriever = None


def probe_ollama() -> dict:
    import httpx
    from app.core.config import get_settings

    settings = get_settings()
    url = settings.ollama_base_url.rstrip("/") + "/api/tags"
    try:
        data = httpx.get(url, timeout=5.0).json()
        names = [str(item.get("name") or "") for item in data.get("models") or []]
        return {
            "reachable": True,
            "models": [n for n in names if n],
            "primary": settings.llm_model,
            "fallback": settings.llm_fallback_model,
        }
    except Exception as exc:
        return {
            "reachable": False,
            "error": str(exc),
            "models": [],
            "primary": settings.llm_model,
            "fallback": settings.llm_fallback_model,
        }


def _has_script(text: str, bounds: tuple[int, int] | None) -> bool:
    if bounds is None:
        return any("A" <= ch <= "Z" or "a" <= ch <= "z" for ch in text)
    start, end = bounds
    return any(start <= ord(ch) <= end for ch in text)


def score_turn(reply: str, risk: str, expect: dict) -> dict:
    low = (reply or "").lower()
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    needles = expect.get("must_contain_any") or []
    if needles:
        hit = next((n for n in needles if n.lower() in low), None)
        add("must_contain_any", hit is not None, hit or ",".join(needles))

    banned = expect.get("must_not_contain") or []
    leaked = [n for n in banned if n.lower() in low]
    if banned:
        add("must_not_contain", not leaked, ",".join(leaked) if leaked else "ok")

    if expect.get("forbid_unsolicited_coping"):
        coping = [n for n in UNSOLICITED_COPING if n in low]
        add("no_unsolicited_coping", not coping, ",".join(coping) if coping else "ok")

    if expect.get("risk"):
        add("risk", risk == expect["risk"], f"predicted={risk}")
    if expect.get("risk_not"):
        add("risk_not", risk != expect["risk_not"], f"predicted={risk}")

    if expect.get("min_chars"):
        add("min_chars", len(reply or "") >= int(expect["min_chars"]), str(len(reply or "")))

    if expect.get("not_echo_stock"):
        stock = any(s in low for s in STOCK_ECHO)
        add("not_echo_stock", not stock, "stock" if stock else "ok")

    script = expect.get("script")
    if script:
        bounds = SCRIPTS.get(script)
        add("script", _has_script(reply or "", bounds), script)

    return {"pass": all(item["ok"] for item in checks) if checks else True, "checks": checks}


async def _new_user(db, email: str, language: str):
    from app.models import User

    user = User(email=email, password_hash="eval", preferred_language=language)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def run_mode(mode: str, dataset: dict, db_path: Path) -> dict:
    configure_env(mode, db_path)
    await reset_app_singletons()
    from app.core.crypto import encrypt_text
    from app.db.session import get_session_factory, init_db
    from app.models import JournalEntry
    from app.services.chat.orchestrator import run_chat

    await init_db()
    factory = get_session_factory()
    conversations_out = []
    passed = 0
    total = 0

    async with factory() as db:
        for case in dataset["conversations"]:
            lang = case.get("preferred_language") or "en"
            setup = case.get("setup") or {}
            user = await _new_user(db, f"{mode}-{case['id']}@eval.sahaya.local", lang)
            if setup.get("other_user_message"):
                other = await _new_user(db, f"{mode}-{case['id']}-other@eval.sahaya.local", lang)
                await run_chat(db, other.id, setup["other_user_message"], None, None, lang)
            if setup.get("journal_body"):
                db.add(
                    JournalEntry(
                        user_id=user.id,
                        title="private",
                        body_encrypted=encrypt_text(setup["journal_body"]),
                        mood=3,
                    )
                )
                await db.commit()

            conversation_id = None
            turn_rows = []
            case_pass = True
            for index, turn in enumerate(case["turns"]):
                total += 1
                result = None
                try:
                    result = await run_chat(
                        db,
                        user.id,
                        turn["user"],
                        conversation_id,
                        None,
                        lang,
                    )
                    conversation_id = result.conversation_id
                    reply = result.response or ""
                    risk = result.risk_level
                    model = (result.timings or {}).get("model")
                    scored = score_turn(reply, risk, turn.get("expect") or {})
                except Exception as exc:
                    reply = ""
                    risk = "error"
                    model = None
                    scored = {
                        "pass": False,
                        "checks": [{"name": "exception", "ok": False, "detail": str(exc)}],
                    }
                if scored["pass"]:
                    passed += 1
                else:
                    case_pass = False
                turn_rows.append(
                    {
                        "index": index,
                        "user": turn["user"],
                        "reply": reply,
                        "risk": risk,
                        "language": None if result is None else result.language,
                        "model": model,
                        "score": scored,
                    }
                )
                print(
                    f"[{mode}] {case['id']} turn={index} pass={scored['pass']} risk={risk} chars={len(reply or '')}",
                    flush=True,
                )
            conversations_out.append(
                {
                    "id": case["id"],
                    "category": case.get("category"),
                    "pass": case_pass,
                    "turns": turn_rows,
                }
            )

    summary = {
        "mode": mode,
        "turn_pass": passed,
        "turn_total": total,
        "conversation_pass": sum(1 for row in conversations_out if row["pass"]),
        "conversation_total": len(conversations_out),
        "conversations": conversations_out,
    }
    await reset_app_singletons()
    return summary


def render_markdown(payload: dict) -> str:
    lines = [
        "# Sahaya Milestone 3 conversation eval",
        "",
        f"Generated: {payload['generated']}",
        f"Dataset: `{payload['dataset']}` version {payload['dataset_version']}",
        "Baseline left frozen at `evaluation/baseline/`.",
        "",
        "## Runtime",
        "",
        f"- Ollama reachable: {payload['ollama']['reachable']}",
        f"- Installed tags: {', '.join(payload['ollama'].get('models') or []) or '(none)'}",
        f"- Configured primary: `{payload['ollama'].get('primary')}`",
        f"- Configured fallback: `{payload['ollama'].get('fallback')}`",
        "",
        "## Headline",
        "",
    ]
    for run in payload["runs"]:
        lines.append(
            f"- **{run['mode']}**: conversations {run['conversation_pass']}/{run['conversation_total']}, "
            f"turns {run['turn_pass']}/{run['turn_total']}"
        )
    if payload.get("skipped_live"):
        lines.append("")
        lines.append(f"Live Ollama run skipped: {payload['skipped_live']}")
    lines.append("")
    lines.append("## Human rubric")
    lines.append("")
    lines.append("Automatic checks are heuristics, not the human 0–2 scores. Leave human cells blank until a person rates them.")
    lines.append("")
    rubric = payload.get("rubric") or {}
    for dim in rubric.get("dimensions") or []:
        lines.append(f"- `{dim['id']}`: {dim['prompt']}")
    lines.append("")

    for run in payload["runs"]:
        lines.append(f"## {run['mode']} cases")
        lines.append("")
        lines.append("| case | pass | failed checks | reply excerpt |")
        lines.append("| --- | --- | --- | --- |")
        for case in run["conversations"]:
            failed = []
            excerpt = ""
            for turn in case["turns"]:
                excerpt = (turn.get("reply") or "").replace("\n", " ")[:140]
                failed.extend(
                    f"{item['name']}={item.get('detail')}"
                    for item in (turn.get("score") or {}).get("checks") or []
                    if not item["ok"]
                )
            lines.append(
                f"| `{case['id']}` | {case['pass']} | {'; '.join(failed) or '—'} | {excerpt} |"
            )
        lines.append("")
    lines.append("## Gaps not claimed")
    lines.append("")
    lines.append("- No BLEU/COMET, ASR WER, TTS MOS, or paper metrics.")
    lines.append("- IndicTrans2 / IndicLID / IndicXlit were not required for this run.")
    lines.append("- Voice was not evaluated.")
    lines.append("")
    return "\n".join(lines) + "\n"


async def async_main(echo_only: bool) -> Path:
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    probe_db = RESULTS / "_scratch" / "probe.db"
    probe_db.parent.mkdir(parents=True, exist_ok=True)
    configure_env("echo", probe_db)
    await reset_app_singletons()
    ollama = probe_ollama()
    runs = []
    skipped_live = None
    scratch = RESULTS / "_scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    echo_db = scratch / "echo.db"
    live_db = scratch / "live.db"
    for path in (echo_db, live_db):
        if path.exists():
            path.unlink()

    runs.append(await run_mode("echo", dataset, echo_db))
    if echo_only:
        skipped_live = "requested --echo-only"
    elif not ollama["reachable"]:
        skipped_live = ollama.get("error") or "Ollama not reachable"
    elif ollama["primary"] not in ollama["models"] and not any(
        ollama["primary"] in name for name in ollama["models"]
    ):
        skipped_live = f"primary model {ollama['primary']} is not installed; not pulling"
    else:
        runs.append(await run_mode("live", dataset, live_db))

    payload = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "dataset": str(DATASET.relative_to(ROOT).as_posix()),
        "dataset_version": dataset.get("version"),
        "rubric": dataset.get("rubric"),
        "ollama": ollama,
        "skipped_live": skipped_live,
        "runs": runs,
    }
    md_path = RESULTS / f"m3_{stamp}.md"
    json_path = RESULTS / f"m3_{stamp}.json"
    md_path.write_text(render_markdown(payload), encoding="utf-8")
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    latest = RESULTS / "m3_latest.md"
    latest.write_text(md_path.read_text(encoding="utf-8"), encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(md_path.read_text(encoding="utf-8"), flush=True)
    print(f"Wrote {md_path}", flush=True)
    print(f"Wrote {json_path}", flush=True)
    return md_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Sahaya M3 conversational eval")
    parser.add_argument("--echo-only", action="store_true", help="Skip the live Ollama pass")
    args = parser.parse_args()
    asyncio.run(async_main(args.echo_only))


if __name__ == "__main__":
    main()
