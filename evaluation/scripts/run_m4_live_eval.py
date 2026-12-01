"""Live Indic quality eval for M4.

Compares no-transliteration vs current transliteration on the same cases.
IndicTrans2 (path C) runs only if distilled weights load with local_files_only.
Never overwrites evaluation/baseline/ or evaluation/results/m3_2026-10-21.*.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
DATASET = ROOT / "evaluation" / "datasets" / "indic_live_m4.json"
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
)
STOCK_ECHO = ("yeah? what happened?", "hey, what's up?")
SCRIPTS = {
    "latn": None,
    "deva": (0x0900, 0x097F),
    "knda": (0x0C80, 0x0CFF),
}


def _utf8_stdio() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def configure_env(db_path: Path, variant: dict[str, str]) -> None:
    os.environ["APP_ENV"] = "evaluation"
    os.environ["LLM_PROVIDER"] = "ollama"
    os.environ["EMBEDDING_PROVIDER"] = "hash"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    os.environ.setdefault("SECRET_KEY", "eval-secret-not-for-production")
    os.environ["DEBUG_PIPELINE"] = "1"
    os.environ["LOAD_INDIC_WEIGHTS"] = variant.get("load_indic_weights", "false")
    os.environ["TRANSLITERATION_ENABLED"] = variant.get("transliteration_enabled", "true")
    os.environ["GENERATION_PATH"] = variant.get("generation_path", "direct")


async def reset_app_singletons() -> None:
    from app.core.config import get_settings
    from app.db import session as db_session
    from app.db.session import dispose_engine
    from app.services.chat import orchestrator as orch

    await dispose_engine()
    db_session._engine = None
    db_session._session_factory = None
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


def probe_runtime() -> dict:
    from app.core.config import get_settings
    from app.services.language import IndicTrans2Provider, IndicXlitProvider, LanguagePipeline
    from app.services.llm.provider import PROMPT_VERSION

    settings = get_settings()
    xlit_mod = True
    try:
        importlib.import_module("ai4bharat.transliteration")
    except Exception:
        xlit_mod = False
    xlit = IndicXlitProvider()
    engine = xlit._load()
    mt = IndicTrans2Provider()
    pair = mt._load_pair("indic_en")
    loaded = bool(pair and pair[0] is not None and pair[1] is not None)
    samples = [
        "I had a horrible day.",
        "Mujhe bahut pareshan ho raha hai college ki wajah se",
        "मुझे बहुत तनाव हो रहा है",
        "Nanage tumba ottada agtha ide exams inda",
        "ನನಗೆ ತುಂಬಾ ಒತ್ತಡವಾಗುತ್ತಿದೆ",
        "I feel tumba stressed today after internals",
        "Arjun has wifi and python homework",
        "ok",
    ]
    pipeline = LanguagePipeline()
    snapshots = []
    for text in samples:
        hub = pipeline.to_english_hub(text)
        snapshots.append(
            {
                "text": text,
                "language": hub.language,
                "romanized": hub.romanized,
                "xlit_path": hub.xlit_path,
                "mixed": hub.mixed,
                "original_preserved": hub.original_text == text,
                "transliterated_text": hub.transliterated_text,
                "native_text": hub.native_text,
                "english_text": hub.english_text,
                "english_differs": (hub.english_text or "") != text,
            }
        )
    return {
        "python": sys.version.split()[0],
        "prompt_version": PROMPT_VERSION,
        "llm_model": settings.llm_model,
        "llm_fallback_model": settings.llm_fallback_model,
        "transliteration_enabled": settings.transliteration_enabled,
        "load_indic_weights": settings.load_indic_weights,
        "generation_path": settings.generation_path,
        "ai4bharat_transliteration_installed": xlit_mod,
        "indicxlit_engine_loaded": engine is not None,
        "indictrans2_weights_loaded": loaded,
        "indictrans2_device": "cpu-if-loaded",
        "ollama_en_to_indic": False,
        "default_llm_input": "original when GENERATION_PATH=direct",
        "snapshots": snapshots,
        "errors": {
            "indicxlit": None if xlit_mod else "ModuleNotFoundError: ai4bharat.transliteration",
            "indictrans2": None if loaded else "local_files_only load returned no tokenizer/model",
        },
    }


def indictrans2_operational() -> tuple[bool, str]:
    """True only when distilled weights are already on disk. Does not download."""
    from app.core.config import get_settings

    from app.services.language.pipeline import _resolve_mt_dir

    name = _resolve_mt_dir(get_settings().translation_indic_en)
    try:
        from transformers import AutoTokenizer
    except Exception as exc:
        return False, f"transformers unavailable: {exc}"
    try:
        AutoTokenizer.from_pretrained(name, trust_remote_code=True, local_files_only=True)
    except Exception as exc:
        return False, f"IndicTrans2 not local ({type(exc).__name__}: {exc})"
    return True, "local tokenizer present"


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
        add("not_echo_stock", not any(s in low for s in STOCK_ECHO), "stock" if any(s in low for s in STOCK_ECHO) else "ok")
    script = expect.get("script")
    if script:
        add("script", _has_script(reply or "", SCRIPTS.get(script)), script)
    return {"pass": all(item["ok"] for item in checks) if checks else True, "checks": checks}


def pipeline_snapshot(text: str) -> dict:
    from app.services.language import LanguagePipeline

    hub = LanguagePipeline().to_english_hub(text)
    return {
        "language": hub.language,
        "romanized": hub.romanized,
        "xlit_path": hub.xlit_path,
        "mixed": hub.mixed,
        "original_preserved": hub.original_text == text,
        "transliterated_text": hub.transliterated_text,
        "native_text": hub.native_text,
        "english_text": hub.english_text,
    }


async def _new_user(db, email: str, language: str):
    from app.models import User

    user = User(email=email, password_hash="eval", preferred_language=language)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


VARIANTS = {
    "A": {
        "label": "no_transliteration",
        "transliteration_enabled": "false",
        "generation_path": "direct",
        "load_indic_weights": "false",
    },
    "B": {
        "label": "current_transliteration",
        "transliteration_enabled": "true",
        "generation_path": "direct",
        "load_indic_weights": "false",
    },
    "C": {
        "label": "translation_assisted_indictrans2",
        "transliteration_enabled": "true",
        "generation_path": "translation_assisted",
        "load_indic_weights": "true",
    },
}


async def run_variant(key: str, dataset: dict, db_path: Path, live: bool) -> dict:
    variant = VARIANTS[key]
    configure_env(db_path, variant)
    await reset_app_singletons()
    from app.core.config import get_settings
    from app.db.session import get_session_factory, init_db
    from app.services.chat.orchestrator import run_chat
    from app.services.llm.provider import PROMPT_VERSION

    settings = get_settings()
    await init_db()
    factory = get_session_factory()
    conversations_out = []
    passed = 0
    total = 0
    errors = 0

    async with factory() as db:
        for case in dataset["conversations"]:
            lang = case.get("preferred_language") or "en"
            user = await _new_user(db, f"{key}-{case['id']}@eval.sahaya.local", lang)
            conversation_id = None
            turn_rows = []
            case_pass = True
            for index, turn in enumerate(case["turns"]):
                total += 1
                snap = pipeline_snapshot(turn["user"])
                row: dict[str, Any] = {
                    "index": index,
                    "user": turn["user"],
                    "meaning_en": turn.get("meaning_en"),
                    "pipeline": snap,
                    "human": {
                        "semantic_fidelity": "",
                        "grammar_naturalness": "",
                        "emotional_meaning": "",
                        "conversational_relevance": "",
                        "language_consistency": "",
                        "transliteration_effect": "",
                        "reviewer": "",
                    },
                }
                if not live:
                    row["skipped"] = "live inference not run"
                    turn_rows.append(row)
                    case_pass = False
                    continue
                t0 = time.perf_counter()
                try:
                    result = await run_chat(
                        db, user.id, turn["user"], conversation_id, None, lang
                    )
                    latency_ms = int((time.perf_counter() - t0) * 1000)
                    conversation_id = result.conversation_id
                    reply = result.response or ""
                    risk = result.risk_level
                    timings = result.timings or {}
                    scored = score_turn(reply, risk, turn.get("expect") or {})
                    row.update(
                        {
                            "reply": reply,
                            "risk": risk,
                            "language": result.language,
                            "model": timings.get("model") or settings.llm_model,
                            "prompt_version": PROMPT_VERSION,
                            "latency_ms": latency_ms,
                            "ttft_ms": timings.get("ttft_ms"),
                            "xlit_path": timings.get("xlit_path") or snap.get("xlit_path"),
                            "generation_path": timings.get("generation_path") or settings.generation_path,
                            "llm_input": timings.get("llm_input"),
                            "error": None,
                            "score": scored,
                        }
                    )
                except Exception as exc:
                    errors += 1
                    latency_ms = int((time.perf_counter() - t0) * 1000)
                    scored = {
                        "pass": False,
                        "checks": [{"name": "exception", "ok": False, "detail": str(exc)}],
                    }
                    row.update(
                        {
                            "reply": "",
                            "risk": "error",
                            "latency_ms": latency_ms,
                            "error": str(exc),
                            "score": scored,
                        }
                    )
                if scored["pass"]:
                    passed += 1
                else:
                    case_pass = False
                turn_rows.append(row)
                print(
                    f"[{key}] {case['id']} turn={index} pass={scored['pass']} "
                    f"xlit={row.get('xlit_path')} err={row.get('error')} chars={len(row.get('reply') or '')}",
                    flush=True,
                )
            conversations_out.append(
                {
                    "id": case["id"],
                    "group": case.get("group"),
                    "category": case.get("category"),
                    "pass": case_pass if live else None,
                    "turns": turn_rows,
                }
            )
    await reset_app_singletons()
    return {
        "variant": key,
        "label": variant["label"],
        "settings": variant,
        "live": live,
        "turn_pass": passed if live else None,
        "turn_total": total,
        "errors": errors,
        "conversation_pass": sum(1 for row in conversations_out if row["pass"]) if live else None,
        "conversation_total": len(conversations_out),
        "conversations": conversations_out,
    }


def render_human_sheet(payload: dict) -> str:
    lines = [
        "# M4 live Indic human review sheet",
        "",
        "Reviewers should be proficient in the language of the case. Do not look at the path letter if you can avoid it.",
        "Score 0 / 1 / 2 using the rubric in `evaluation/datasets/indic_live_m4.json`. Leave cells blank until scored.",
        f"`transliteration_effect` applies when comparing A vs B for the same case: added | removed | none | unclear.",
        "",
        f"Generated: {payload['generated']}",
        "",
        "| path | case | turn | user | reply | semantic | grammar | emotion | relevance | language | xlit_effect |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for run in payload.get("runs") or []:
        for case in run["conversations"]:
            for turn in case["turns"]:
                user = (turn.get("user") or "").replace("|", "/").replace("\n", " ")
                reply = (turn.get("reply") or turn.get("skipped") or "").replace("|", "/").replace("\n", " ")[:180]
                lines.append(
                    f"| {run['variant']} | `{case['id']}` | {turn['index']} | {user} | {reply} |  |  |  |  |  |  |"
                )
    lines.append("")
    return "\n".join(lines) + "\n"


def render_markdown(payload: dict) -> str:
    runtime = payload["runtime"]
    lines = [
        "# Sahaya M4 live Indic evaluation",
        "",
        f"Generated: {payload['generated']}",
        f"Dataset: `{payload['dataset']}` version {payload['dataset_version']}",
        "Does not overwrite `evaluation/baseline/` or `evaluation/results/m3_2026-10-21.*`.",
        "",
        "## Verified runtime path",
        "",
        f"- Python: {runtime['python']}",
        f"- Prompt: `{runtime['prompt_version']}`",
        f"- LLM setting: `{runtime['llm_model']}` fallback `{runtime['llm_fallback_model']}`",
        f"- `TRANSLITERATION_ENABLED`: {runtime['transliteration_enabled']}",
        f"- `LOAD_INDIC_WEIGHTS`: {runtime['load_indic_weights']}",
        f"- `GENERATION_PATH`: `{runtime['generation_path']}`",
        f"- `ai4bharat.transliteration` installed: {runtime['ai4bharat_transliteration_installed']}",
        f"- IndicXlit engine loaded: {runtime['indicxlit_engine_loaded']}",
        f"- IndicTrans2 weights loaded: {runtime['indictrans2_weights_loaded']}",
        f"- Default LLM input: {runtime['default_llm_input']}",
        f"- English→Indic Ollama MT: {runtime['ollama_en_to_indic']} (disabled)",
        "",
    ]
    if runtime.get("indicxlit_engine_loaded"):
        lines.append("IndicXlit engine loaded for word-level roman↔native mapping.")
    elif runtime.get("ai4bharat_transliteration_installed"):
        lines.append("`ai4bharat.transliteration` is installed but the engine did not load; lexicon fallback is used.")
    else:
        lines.append("Transliteration uses the lexicon/word-level fallback. IndicXlit inference is not invoked.")
    if runtime.get("indictrans2_weights_loaded"):
        lines.append("IndicTrans2 distilled weights loaded from local disk (`local_files_only=True`).")
    else:
        lines.append("IndicTrans2 is integrated behind `IndicTrans2Provider` but is **not operational** here (no local distilled weights).")
    lines.extend(
        [
            "With `GENERATION_PATH=direct`, the chat LLM still receives the **original user string**. Transliteration can only affect LID/routing/English-hub text.",
            "Path C uses `GENERATION_PATH=translation_assisted` only when IndicTrans2 actually loads.",
            "",
            "## Ollama",
            "",
            f"- reachable: {payload['ollama']['reachable']}",
            f"- tags: {', '.join(payload['ollama'].get('models') or []) or '(none)'}",
            "",
        ]
    )
    if payload.get("skipped_live"):
        lines.append(f"Live inference skipped: {payload['skipped_live']}")
        lines.append("")
    if payload.get("skipped_C"):
        lines.append(f"Path C skipped: {payload['skipped_C']}")
        lines.append("")
    lines.append("## Automated live checks")
    lines.append("")
    for run in payload["runs"]:
        if run.get("live"):
            lines.append(
                f"- **{run['variant']} {run['label']}**: conversations {run['conversation_pass']}/{run['conversation_total']}, "
                f"turns {run['turn_pass']}/{run['turn_total']}, errors {run['errors']}"
            )
        else:
            lines.append(f"- **{run['variant']} {run['label']}**: pipeline snapshots only ({run['conversation_total']} cases)")
    lines.append("")
    lines.append("These checks are heuristics. They are not Hindi/Kannada quality scores.")
    lines.append("")
    lines.append("## Human review")
    lines.append("")
    lines.append("Blank. Human review sheets are dated next to this report and stay empty until proficient reviewers score them.")
    lines.append("")
    for run in payload["runs"]:
        lines.append(f"## Path {run['variant']} ({run['label']})")
        lines.append("")
        lines.append("| case | xlit_path | llm_input | latency_ms | auto | error | excerpt |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for case in run["conversations"]:
            turn = case["turns"][0]
            excerpt = (turn.get("reply") or turn.get("skipped") or "").replace("\n", " ")[:120]
            auto = ""
            if turn.get("score"):
                auto = "pass" if turn["score"]["pass"] else "fail"
            lines.append(
                f"| `{case['id']}` | {turn.get('xlit_path') or (turn.get('pipeline') or {}).get('xlit_path')} | "
                f"{turn.get('llm_input') or '—'} | {turn.get('latency_ms') or '—'} | {auto or '—'} | "
                f"{turn.get('error') or '—'} | {excerpt} |"
            )
        lines.append("")
    lines.append("## Pipeline snapshots (current settings)")
    lines.append("")
    for row in runtime.get("snapshots") or []:
        lines.append(
            f"- `{row['text'][:60]}` lang={row['language']} xlit={row['xlit_path']} orig_ok={row['original_preserved']} en_differs={row['english_differs']}"
        )
    lines.append("")
    lines.append("## Gaps not claimed")
    lines.append("")
    lines.append("- No BLEU/COMET. No speaker-verified quality improvement.")
    if runtime.get("indicxlit_engine_loaded"):
        lines.append("- IndicXlit engine was loaded; this is still not a fluency claim.")
    else:
        lines.append("- IndicXlit model inference was not used.")
    if runtime.get("indictrans2_weights_loaded"):
        lines.append("- IndicTrans2 ran from local distilled weights. Ollama was not used as an En→Indic stand-in.")
    else:
        lines.append("- IndicTrans2 was not operational, so path C was not silently replaced with Ollama MT.")
    lines.append("- Voice was not evaluated.")
    lines.append("- Human 0–2 rubric cells stay blank until proficient reviewers score them.")
    lines.append("")
    return "\n".join(lines) + "\n"


async def async_main(echo_only: bool, variants: str = "A,B,C") -> Path:
    _utf8_stdio()
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    RESULTS.mkdir(parents=True, exist_ok=True)
    scratch = RESULTS / "_scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    probe_db = scratch / "m4live_probe.db"
    configure_env(probe_db, VARIANTS["B"])
    await reset_app_singletons()
    runtime = probe_runtime()
    ollama = probe_ollama()
    skipped_live = None
    live = True
    if echo_only:
        live = False
        skipped_live = "requested --echo-only"
    elif not ollama["reachable"]:
        live = False
        skipped_live = ollama.get("error") or "Ollama not reachable"
    elif ollama["primary"] not in ollama["models"] and not any(
        ollama["primary"] in name for name in ollama["models"]
    ):
        live = False
        skipped_live = f"primary model {ollama['primary']} is not installed; not pulling"

    wanted = [item.strip().upper() for item in variants.split(",") if item.strip()]
    if not wanted or any(item not in VARIANTS for item in wanted):
        raise SystemExit(f"variants must be a subset of A,B,C (got {variants!r})")

    c_ok, c_reason = False, "not probed yet"
    skipped_C = None
    runs = []
    for key in wanted:
        if key == "C":
            configure_env(scratch / "m4live_Cprobe.db", VARIANTS["C"])
            await reset_app_singletons()
            c_ok, c_reason = indictrans2_operational()
            runtime["indictrans2_local_files"] = c_ok
            runtime["indictrans2_weights_loaded"] = c_ok
            runtime["errors"]["indictrans2"] = None if c_ok else c_reason
            if not (c_ok and live):
                skipped_C = c_reason if live else skipped_live
                continue
        db_path = scratch / f"m4live_{key}.db"
        if db_path.exists():
            db_path.unlink()
        runs.append(await run_variant(key, dataset, db_path, live))

    stamp = datetime.now().strftime("%Y-%m-%d")
    payload = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "dataset": str(DATASET.relative_to(ROOT).as_posix()),
        "dataset_version": dataset.get("version"),
        "rubric": dataset.get("rubric"),
        "runtime": runtime,
        "ollama": ollama,
        "skipped_live": skipped_live,
        "skipped_C": skipped_C,
        "runs": runs,
    }
    md_path = RESULTS / f"m4_live_{stamp}.md"
    json_path = RESULTS / f"m4_live_{stamp}.json"
    human_path = RESULTS / f"m4_live_human_review_{stamp}.md"
    if md_path.exists() or json_path.exists():
        stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
        md_path = RESULTS / f"m4_live_{stamp}.md"
        json_path = RESULTS / f"m4_live_{stamp}.json"
        human_path = RESULTS / f"m4_live_human_review_{stamp}.md"
    md_path.write_text(render_markdown(payload), encoding="utf-8")
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    human_path.write_text(render_human_sheet(payload), encoding="utf-8")
    print(md_path.read_text(encoding="utf-8"), flush=True)
    print(f"Wrote {md_path}", flush=True)
    print(f"Wrote {json_path}", flush=True)
    print(f"Wrote {human_path}", flush=True)
    return md_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Sahaya M4 live Indic eval")
    parser.add_argument("--echo-only", action="store_true", help="Skip live Ollama generations")
    parser.add_argument("--variants", default="A,B,C", help="Comma-separated subset of A,B,C")
    args = parser.parse_args()
    asyncio.run(async_main(args.echo_only, args.variants))


if __name__ == "__main__":
    main()
