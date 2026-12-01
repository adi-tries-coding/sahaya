import json
import sys

import httpx

sys.path.insert(0, "backend")
from app.services.llm.provider import SYSTEM_PROMPT, looks_like_reasoning

payload = {
    "model": "mistral:latest",
    "stream": False,
    "keep_alive": "30m",
    "messages": [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "I don't have friends."},
    ],
    "options": {"temperature": 0.6, "num_ctx": 2048, "num_predict": 140},
}
with httpx.Client(timeout=90) as client:
    response = client.post("http://127.0.0.1:11434/api/chat", json=payload)
body = response.json()
message = body.get("message") or {}
text = message.get("content") or ""
print(
    json.dumps(
        {
            "status": response.status_code,
            "keys": sorted(message.keys()),
            "thinking": bool(message.get("thinking")),
            "chars": len(text),
            "reasoning": looks_like_reasoning(text),
            "preview": text[:400],
        },
        ensure_ascii=False,
        indent=2,
    )
)
