"""Minimal Ollama conversational benchmark. Prints metrics only — not full replies."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from app.services.llm.provider import SYSTEM_PROMPT, looks_like_reasoning

BASE = "http://127.0.0.1:11434"
MODEL = "mistral:latest"
PROMPTS = [
    "Hello",
    "I'm sad",
    "I don't have friends",
    "I'm stressed about college",
    "I feel lonely",
    "What is anxiety?",
    "What are grounding techniques?",
    "Tell me about mental-health resources in India.",
    "मुझे बहुत अकेलापन महसूस हो रहा है",
    "ನನಗೆ ತುಂಬಾ ದುಃಖವಾಗಿದೆ",
]


def leak_flags(text: str) -> dict[str, bool]:
    low = text.lower()
    return {
        "reasoning": looks_like_reasoning(text),
        "rag": any(token in low for token in ("notes used", "knowledge base", "retrieved", "sources used")),
        "analysis": low.lstrip().startswith(("okay, the user", "the user said", "first, i need")),
    }


def run_one(client: httpx.Client, prompt: str) -> dict:
    payload = {
        "model": MODEL,
        "stream": True,
        "keep_alive": "30m",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "options": {"temperature": 0.6, "num_ctx": 2048, "num_predict": 140},
    }
    started = time.perf_counter()
    ttft_ms = None
    chunks: list[str] = []
    eval_count = 0
    with client.stream("POST", f"{BASE}/api/chat", json=payload) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line:
                continue
            data = json.loads(line)
            message = data.get("message") or {}
            piece = str(message.get("content") or "")
            if piece:
                if ttft_ms is None:
                    ttft_ms = int((time.perf_counter() - started) * 1000)
                chunks.append(piece)
            if data.get("done"):
                eval_count = int(data.get("eval_count") or 0)
                break
    total_ms = int((time.perf_counter() - started) * 1000)
    text = "".join(chunks).strip()
    flags = leak_flags(text)
    tokens_per_sec = round((eval_count / (total_ms / 1000)), 2) if total_ms else 0
    return {
        "prompt_chars": len(prompt),
        "prompt_kind": "indic" if any(ord(ch) > 127 for ch in prompt) else "en",
        "ttft_ms": ttft_ms,
        "total_ms": total_ms,
        "eval_count": eval_count,
        "tokens_per_sec": tokens_per_sec,
        "response_chars": len(text),
        "reasoning_leak": flags["reasoning"] or flags["analysis"],
        "rag_leak": flags["rag"],
        "preview": text[:80].replace("\n", " "),
    }


def main() -> None:
    rows = []
    with httpx.Client(timeout=httpx.Timeout(120.0, connect=5.0)) as client:
        for prompt in PROMPTS:
            rows.append(run_one(client, prompt))
    ttfts = [r["ttft_ms"] for r in rows if r["ttft_ms"] is not None]
    totals = [r["total_ms"] for r in rows]
    summary = {
        "model": MODEL,
        "n": len(rows),
        "avg_ttft_ms": int(sum(ttfts) / len(ttfts)) if ttfts else None,
        "avg_total_ms": int(sum(totals) / len(totals)) if totals else None,
        "reasoning_leaks": sum(1 for r in rows if r["reasoning_leak"]),
        "rag_leaks": sum(1 for r in rows if r["rag_leak"]),
        "rows": rows,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
