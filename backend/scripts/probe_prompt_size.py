"""Compare fat vs tiny system prompts on mistral. Prints metrics, not a product UI."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.llm.provider import SYSTEM_PROMPT

TINY = "You are Sahaya. Chat naturally. Match their language. Do not diagnose."
PROMPTS = [
    "hey",
    "i'm sad",
    "i dont have friends",
    "college is killing me",
    "what is anxiety?",
    "mujhe bahut lonely feel ho raha hai",
]


def run(system: str, user: str) -> dict:
    started = time.perf_counter()
    ttft = None
    chunks: list[str] = []
    eval_count = 0
    with httpx.Client(timeout=90) as client:
        with client.stream(
            "POST",
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": "mistral:latest",
                "stream": True,
                "keep_alive": "30m",
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "options": {"temperature": 0.8, "num_ctx": 2048, "num_predict": 90},
            },
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                piece = str((data.get("message") or {}).get("content") or "")
                if piece:
                    if ttft is None:
                        ttft = int((time.perf_counter() - started) * 1000)
                    chunks.append(piece)
                if data.get("done"):
                    eval_count = int(data.get("eval_count") or 0)
                    break
    total = int((time.perf_counter() - started) * 1000)
    text = "".join(chunks).strip()
    return {
        "ttft_ms": ttft,
        "total_ms": total,
        "eval_count": eval_count,
        "tok_s": round(eval_count / max(total / 1000, 0.001), 2),
        "chars": len(text),
        "text": text,
    }


def main() -> None:
    tags = httpx.get("http://127.0.0.1:11434/api/tags", timeout=5).json()
    print("SYSTEM_CHARS", len(SYSTEM_PROMPT), "TINY_CHARS", len(TINY))
    for model in tags.get("models", []):
        details = model.get("details") or {}
        print(
            "MODEL",
            model.get("name"),
            "size_bytes",
            model.get("size"),
            "family",
            details.get("family"),
            "params",
            details.get("parameter_size"),
            "quant",
            details.get("quantization_level"),
        )
    for user in PROMPTS:
        fat = run(SYSTEM_PROMPT, user)
        tiny = run(TINY, user)
        print(json.dumps({"user": user, "fat": fat, "tiny": tiny}, ensure_ascii=False))


if __name__ == "__main__":
    main()
