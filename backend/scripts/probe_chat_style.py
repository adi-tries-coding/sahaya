import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
from app.services.llm.provider import SYSTEM_PROMPT

payload = {
    "model": "mistral:latest",
    "stream": False,
    "keep_alive": "30m",
    "messages": [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "I don't know what to do"},
    ],
    "options": {
        "temperature": 0.8,
        "num_ctx": 2048,
        "num_predict": 90,
        "stop": [
            "One thing that might help",
            "If you need more support",
            "There are resources available",
            "I'm really sorry to hear that you're feeling",
        ],
    },
}
with httpx.Client(timeout=90) as client:
    response = client.post("http://127.0.0.1:11434/api/chat", json=payload)
text = (response.json().get("message") or {}).get("content") or ""
print(json.dumps({"preview": text.strip(), "chars": len(text)}, ensure_ascii=False, indent=2))
