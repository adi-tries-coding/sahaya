"""One-shot probe of the local Ollama chat API. Does not log user secrets."""

from __future__ import annotations

import json
import time

import httpx

BASE = "http://127.0.0.1:11434"
SYSTEM = (
    "You are Sahaya, a warm conversational support assistant. "
    "Return only the final user-facing response. "
    "Do not provide analysis or reasoning."
)
USER = "I don't have friends."


def summarize(data: dict) -> dict:
    message = data.get("message") or {}
    content = str(message.get("content") or data.get("response") or "")
    thinking = str(message.get("thinking") or "")
    return {
        "top_keys": sorted(data.keys()),
        "message_keys": sorted(message.keys()) if message else [],
        "content_preview": content[:400],
        "content_chars": len(content),
        "thinking_chars": len(thinking),
        "thinking_preview": thinking[:200],
        "eval_count": data.get("eval_count"),
        "eval_duration_ns": data.get("eval_duration"),
        "load_duration_ns": data.get("load_duration"),
        "prompt_eval_count": data.get("prompt_eval_count"),
        "total_duration_ns": data.get("total_duration"),
    }


def chat(model: str, think: bool | None, extra_user_prefix: str = "") -> dict:
    user = f"{extra_user_prefix}{USER}" if extra_user_prefix else USER
    payload: dict = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
        "keep_alive": "10m",
        "options": {"num_predict": 160, "temperature": 0.6, "num_ctx": 1024},
    }
    if think is not None:
        payload["think"] = think
    started = time.perf_counter()
    with httpx.Client(timeout=httpx.Timeout(90.0, connect=5.0)) as client:
        response = client.post(f"{BASE}/api/chat", json=payload)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
    return {
        "model": model,
        "think": think,
        "http_status": response.status_code,
        "elapsed_ms": elapsed_ms,
        "summary": summarize(body) if response.status_code < 400 else {"error": response.text[:300]},
    }


def stream_ttft(model: str, think: bool | None) -> dict:
    payload: dict = {
        "model": model,
        "stream": True,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": USER},
        ],
        "options": {"num_predict": 80, "temperature": 0.6, "num_ctx": 1024},
    }
    if think is not None:
        payload["think"] = think
    started = time.perf_counter()
    ttft_ms = None
    first_keys = []
    first_piece = ""
    with httpx.Client(timeout=httpx.Timeout(90.0, connect=5.0)) as client:
        with client.stream("POST", f"{BASE}/api/chat", json=payload) as response:
            for line in response.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                message = data.get("message") or {}
                piece = str(message.get("content") or "")
                thinking = str(message.get("thinking") or "")
                if ttft_ms is None and (piece or thinking or data.get("done")):
                    ttft_ms = int((time.perf_counter() - started) * 1000)
                    first_keys = sorted(set(list(data.keys()) + [f"message.{k}" for k in message.keys()]))
                    first_piece = (piece or thinking)[:160]
                if data.get("done"):
                    break
    return {
        "model": model,
        "think": think,
        "ttft_ms": ttft_ms,
        "total_ms": int((time.perf_counter() - started) * 1000),
        "first_keys": first_keys,
        "first_piece": first_piece,
    }


if __name__ == "__main__":
    probes = [
        chat("qwen3:4b", True),
        chat("qwen3:4b", False),
        chat("qwen3:4b", None, extra_user_prefix="/no_think\n"),
        chat("mistral:latest", None),
        stream_ttft("qwen3:4b", False),
        stream_ttft("mistral:latest", None),
    ]
    print(json.dumps(probes, indent=2, ensure_ascii=False))
