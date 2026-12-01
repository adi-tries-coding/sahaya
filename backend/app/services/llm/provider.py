from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

log = logging.getLogger("sahaya.llm")


@dataclass
class LLMResult:
    text: str
    model: str
    fallback_used: bool = False
    ttft_ms: int | None = None
    total_ms: int | None = None
    eval_count: int | None = None
    thinking_chars: int = 0


class LLMProvider(Protocol):
    def generate(
        self,
        prompt: str,
        context: str = "",
        system: str = "",
        history: list[dict] | None = None,
        reply_language: str = "en",
        intent: str = "CASUAL",
    ) -> LLMResult: ...

    def iter_generate(
        self,
        prompt: str,
        context: str = "",
        system: str = "",
        history: list[dict] | None = None,
        reply_language: str = "en",
        intent: str = "CASUAL",
    ) -> Iterator[str]: ...


MONOLOGUE_HINTS = (
    "okay, the user",
    "ok, the user",
    "the user just said",
    "the user said",
    "the user says",
    "first, i need",
    "first i need",
    "i need to remember",
    "they're sharing",
    "they are sharing",
    "what they need right now",
    "i should avoid",
    "i mustn't",
    "i must not",
    "the key is to",
    "mirror their words",
    "in indian context",
    "they're clearly feeling",
    "let me think",
    "let me craft",
    "we are in a conversation",
    "we are starting a conversation",
    "as sahaya",
    "draft response",
    "why this works",
    "steps for response",
    "as per the instructions",
    "the instructions say",
    "response idea",
    "chain-of-thought",
    "/no_think",
    "i should be warm",
    "i should respond",
    "i should acknowledge",
    "without being pushy",
    "do not mention sources",
    "it's probably just a tag",
)

DRAFT_RE = re.compile(
    r"(?:draft|final|chosen)\s+response\s*:?\s*[\"“](.+?)[\"”]",
    re.I | re.S,
)

ARTIFACT_HEAD = re.compile(
    r"(?is)^\s*(?:analysis|reasoning|internal reasoning|thought process|"
    r"draft response|final response)\s*:\s*"
)


def looks_like_reasoning(text: str) -> bool:
    low = text.lower().lstrip()
    if any(hint in low for hint in MONOLOGUE_HINTS):
        return True
    if low.startswith(("okay,", "ok,", "hmm", "first,", "wait,")):
        if "the user" in low or "i need" in low or "i should" in low:
            return True
    if "the user" in low and ("i need" in low or "i should" in low or "i must" in low):
        return True
    return False


def _clean_candidate(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().strip('"“”')


def _is_spoken_reply(text: str) -> bool:
    if not text or len(text) < 40:
        return False
    low = text.lower()
    if looks_like_reasoning(text):
        return False
    if low.startswith(("okay,", "ok,", "first,", "hmm", "the user", "wait,")):
        return False
    blocked = ("instruction", "they say hi", "do not mention", "as per", "the user", "/no_think")
    return not any(bad in low for bad in blocked)


def _extract_user_facing(text: str) -> str:
    draft = DRAFT_RE.search(text)
    if draft:
        candidate = _clean_candidate(draft.group(1))
        if _is_spoken_reply(candidate):
            return candidate
    quotes = re.findall(r'"([^"\n]{8,280})"', text)
    quotes += re.findall(r"“([^”\n]{8,280})”", text)
    dangling = re.search(r'"([^"\n]{8,280})\s*$', text.strip())
    if dangling:
        quotes.append(dangling.group(1))
    for candidate in reversed(quotes):
        cleaned = _clean_candidate(candidate)
        if _is_spoken_reply(cleaned):
            return cleaned
    return ""


def strip_thinking(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)
    text = re.sub(r"<think>.*", "", text, flags=re.S | re.I)
    text = re.sub(r"</think>", "", text, flags=re.I)
    text = ARTIFACT_HEAD.sub("", text).strip()
    if looks_like_reasoning(text):
        text = _extract_user_facing(text)
    return strip_citation_leak(text)


CITATION_LEAK = re.compile(
    r"(?im)^.*\b(notes used|public-health|public health coping|retrieved education|"
    r"knowledge base|background notes|education notes|coping ideas i mentioned|"
    r"as i mentioned earlier|sources used|i used the retrieved).*$"
)


def strip_citation_leak(text: str) -> str:
    if not text:
        return ""
    cleaned = []
    for line in text.splitlines():
        if CITATION_LEAK.search(line):
            continue
        if re.search(r"\b(notes used|sources used)\b", line, re.I):
            continue
        cleaned.append(line)
    text = "\n".join(cleaned).strip()
    text = re.sub(
        r"(?is)[,.]?\s*(like )?the public-health coping ideas i mentioned earlier\.?",
        "",
        text,
    )
    return re.sub(r"\n{3,}", "\n\n", text).strip()


LECTURE_MARKERS = (
    "i'm really sorry to hear that you're feeling",
    "im really sorry to hear that you're feeling",
    "it can be tough when",
    "one thing that might help",
    "if you need more support",
    "there are resources available",
    "process your emotions",
    "reach out to someone close to you",
)

LECTURE_TAIL = re.compile(
    r"(?is)(?:one thing that might help|you could also reach out|"
    r"if you need more support|there are resources available|"
    r"taking some time for yourself).*"
)


STOCK_PHRASES = (
    "your feelings are valid",
    "thank you for sharing",
    "i'm here for you",
    "i'm here to support you",
    "i am here to support you",
    "you don't have to go through this alone",
    "i hear you",
    "that sounds really difficult",
    "that must be really hard",
    "would you like to tell me more",
    "i'm glad you reached out",
)

INVENTED_HISTORY = re.compile(
    r"(?is)[^.?\n]*(your last message|you seemed|as you mentioned(?: earlier)?|"
    r"from what you.?ve told me|you.?ve been feeling this way|"
    r"earlier in (?:this )?(?:chat|conversation))[^.?\n]*[.?!]?"
)


def looks_like_lecture(text: str) -> bool:
    low = (text or "").lower()
    hits = sum(1 for marker in LECTURE_MARKERS if marker in low)
    stock = sum(1 for phrase in STOCK_PHRASES if phrase in low)
    return hits >= 2 or stock >= 2 or ("tele-manas" in low and "sorry to hear" in low)


def strip_invented_history(text: str) -> str:
    if not text:
        return ""
    cleaned = INVENTED_HISTORY.sub("", text)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def parse_final_response(text: str, *, first_turn: bool = False) -> str:
    text = strip_counseling_script(strip_thinking(text)).strip()
    if first_turn:
        text = strip_invented_history(text)
    return text


def _load_system_prompt() -> str:
    path = Path(__file__).resolve().parents[2] / "prompts" / "sahaya_v1.txt"
    try:
        text = path.read_text(encoding="utf-8").strip()
        if text:
            return text
    except OSError:
        pass
    return (
        "You are Sahaya, a local mental-health support companion for people in India. "
        "You are not a doctor, therapist, or emergency service. Return only the reply."
    )


SYSTEM_PROMPT = _load_system_prompt()
PROMPT_VERSION = "sahaya_v1.1"

INTENT_PREDICT = {
    "GREETING": 24,
    "CASUAL": 72,
    "EMOTIONAL_SUPPORT": 72,
    "VENTING": 72,
    "JOURNAL": 72,
    "MOOD": 56,
    "GOODBYE": 16,
    "KNOWLEDGE": 110,
    "COPING_INFORMATION": 110,
    "RESOURCE_SEARCH": 80,
}


def strip_counseling_script(text: str) -> str:
    """Drop the canned advice/helpline tail. Crisis replies never pass through here."""
    if not text or not looks_like_lecture(text):
        return text
    text = LECTURE_TAIL.sub("", text).strip()
    text = re.sub(r"(?is)[^.?\n]*\b(tele[-\s]?manas|14416)\b[^.?\n]*[.!]?", "", text).strip()
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def is_thinking_model(name: str) -> bool:
    n = (name or "").lower()
    return "qwen3" in n or ":thinking" in n or n.endswith("-thinking")


class EchoLLM:
    """Used in tests, and only if no local model can be reached."""

    def generate(
        self,
        prompt: str,
        context: str = "",
        system: str = "",
        history: list[dict] | None = None,
        reply_language: str = "en",
        intent: str = "CASUAL",
    ) -> LLMResult:
        from app.services.language.catalog import get_language

        spec = get_language(reply_language)
        last = prompt.strip().splitlines()[-1].strip()
        lowered = last.lower()
        greetings = {"hi", "hii", "hello", "hey", "yo", "namaste", "namaskara"}
        if lowered in greetings or len(last) < 8:
            text = "Hey, what's up?" if spec.code == "en" else spec.greeting
        else:
            text = "Yeah? What happened?" if spec.code == "en" else spec.followup
        return LLMResult(text=text, model="echo-fallback", fallback_used=True, ttft_ms=0, total_ms=0)

    def iter_generate(
        self,
        prompt: str,
        context: str = "",
        system: str = "",
        history: list[dict] | None = None,
        reply_language: str = "en",
        intent: str = "CASUAL",
    ) -> Iterator[str]:
        yield self.generate(prompt, context, system, history, reply_language, intent).text


@dataclass
class _StreamStats:
    ttft_ms: int | None = None
    total_ms: int | None = None
    eval_count: int | None = None
    thinking_chars: int = 0
    status: str = "ok"


class OllamaProvider:
    def __init__(self, base_url: str, model: str, fallback_model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.fallback_model = fallback_model
        self._last_stats = _StreamStats()
        self._capabilities: dict[str, list] = {}

    def generate(
        self,
        prompt: str,
        context: str = "",
        system: str = "",
        history: list[dict] | None = None,
        reply_language: str = "en",
        intent: str = "CASUAL",
    ) -> LLMResult:
        text = "".join(self.iter_generate(prompt, context, system, history, reply_language, intent))
        stats = self._last_stats
        text = parse_final_response(text, first_turn=not bool(history))
        if stats.status == "abort" or not text or looks_like_reasoning(text):
            log.warning("Ollama returned no usable reply (status=%s chars=%s)", stats.status, len(text or ""))
            return LLMResult(
                text="I missed that. Can you say it again in a different way?",
                model=self.model,
                fallback_used=True,
                ttft_ms=stats.ttft_ms,
                total_ms=stats.total_ms,
                eval_count=stats.eval_count,
                thinking_chars=stats.thinking_chars,
            )
        return LLMResult(
            text=text,
            model=self.model,
            fallback_used=False,
            ttft_ms=stats.ttft_ms,
            total_ms=stats.total_ms,
            eval_count=stats.eval_count,
            thinking_chars=stats.thinking_chars,
        )

    def iter_generate(
        self,
        prompt: str,
        context: str = "",
        system: str = "",
        history: list[dict] | None = None,
        reply_language: str = "en",
        intent: str = "CASUAL",
    ) -> Iterator[str]:
        import httpx

        messages = self._build_messages(prompt, context, system, history)
        self._last_stats = _StreamStats()
        try:
            from app.core.config import get_settings

            timeout = get_settings().llm_timeout_seconds
            with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0)) as client:
                model = self._resolve_model(client)
                if not model:
                    log.warning("Ollama has no models pulled")
                    yield EchoLLM().generate(prompt, context, system, history, reply_language, intent).text
                    return
                yielded = False
                for piece in self._iter_chat(client, model, messages, intent):
                    yielded = True
                    yield piece
                if not yielded and self.fallback_model and self.fallback_model != model:
                    for piece in self._iter_chat(client, self.fallback_model, messages, intent):
                        yield piece
        except Exception as exc:
            log.warning("Ollama chat failed: %s", exc)
            if not self._last_stats.ttft_ms:
                yield EchoLLM().generate(prompt, context, system, history, reply_language, intent).text

    def _build_messages(
        self,
        prompt: str,
        context: str,
        system: str,
        history: list[dict] | None,
    ) -> list[dict]:
        full_system = system or SYSTEM_PROMPT
        prior = []
        for turn in history or []:
            role = turn.get("role")
            content = parse_final_response(str(turn.get("text") or "").strip())
            if role not in {"user", "assistant"} or not content:
                continue
            if role == "assistant" and (looks_like_reasoning(content) or looks_like_lecture(content)):
                continue
            prior.append({"role": role, "content": content})
        user = prompt.strip()
        if context.strip():
            user = f"{prompt.strip()}\n\n{context.strip()}"
        messages = [{"role": "system", "content": full_system}]
        messages.extend(prior)
        messages.append({"role": "user", "content": user})
        return messages

    def _chat_payload(self, model: str, messages: list[dict], intent: str = "CASUAL") -> dict[str, Any]:
        from app.core.config import get_settings

        settings = get_settings()
        thinking = self._should_think(model)
        predict = min(settings.llm_num_predict, INTENT_PREDICT.get(intent, settings.llm_num_predict))
        payload: dict[str, Any] = {
            "model": model,
            "stream": True,
            "messages": messages,
            "keep_alive": settings.llm_keep_alive,
            "options": {
                "temperature": settings.llm_temperature,
                "num_ctx": min(int(settings.max_context_tokens or 2048), 2048),
                "num_predict": predict,
                "stop": [
                    "One thing that might help",
                    "If you need more support",
                    "There are resources available",
                    "I'm really sorry to hear that you're feeling",
                    "Here are a few suggestions",
                    "Here are a few strategies",
                ],
            },
        }
        if is_thinking_model(model):
            payload["think"] = thinking
            if thinking:
                payload["options"]["num_predict"] = max(predict, 280)
        return payload

    def _iter_chat(self, client: Any, model: str, messages: list[dict], intent: str = "CASUAL") -> Iterator[str]:
        payload = self._chat_payload(model, messages, intent)
        thinking = bool(payload.get("think"))
        leak_guard = (not thinking) and is_thinking_model(model)
        started = time.perf_counter()
        chunks: list[str] = []
        thinking_chars = 0
        try:
            with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
                if response.status_code >= 400:
                    self._last_stats.status = "error"
                    return
                for line in response.iter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    message = data.get("message") or {}
                    thinking_piece = str(message.get("thinking") or "")
                    if thinking_piece:
                        thinking_chars += len(thinking_piece)
                    piece = str(message.get("content") or "")
                    if piece:
                        if self._last_stats.ttft_ms is None:
                            self._last_stats.ttft_ms = int((time.perf_counter() - started) * 1000)
                        chunks.append(piece)
                        so_far = "".join(chunks)
                        if thinking and len(so_far) >= 70 and looks_like_reasoning(so_far) and not _extract_user_facing(so_far):
                            log.warning("Dropped thinking-model content leak")
                            response.close()
                            self._last_stats.status = "abort"
                            self._last_stats.thinking_chars = thinking_chars
                            return
                        if not leak_guard:
                            yield piece
                    if data.get("done"):
                        self._last_stats.eval_count = data.get("eval_count")
                        break
                raw = "".join(chunks)
                if leak_guard:
                    cleaned = parse_final_response(raw)
                    text = cleaned or (raw if raw and not looks_like_reasoning(raw) else "")
                    self._last_stats.total_ms = int((time.perf_counter() - started) * 1000)
                    self._last_stats.thinking_chars = thinking_chars
                    self._last_stats.status = "ok" if text else "empty"
                    if text:
                        yield text
                    return
                self._last_stats.total_ms = int((time.perf_counter() - started) * 1000)
                self._last_stats.thinking_chars = thinking_chars
                self._last_stats.status = "ok" if chunks else "empty"
                if thinking_chars:
                    log.info(
                        "discarded thinking_chars=%s content_chars=%s ttft_ms=%s",
                        thinking_chars,
                        sum(len(c) for c in chunks),
                        self._last_stats.ttft_ms,
                    )
        except Exception as exc:
            log.warning("Ollama stream failed: %s", exc)
            self._last_stats.status = "error"
            self._last_stats.total_ms = int((time.perf_counter() - started) * 1000)

    def _should_think(self, model: str) -> bool:
        from app.core.config import get_settings

        mode = (get_settings().llm_think or "off").strip().lower()
        if mode in {"off", "false", "0"}:
            return False
        if mode == "on":
            return True
        caps = self._capabilities.get(model, [])
        if caps:
            return "thinking" in {str(c).lower() for c in caps}
        return is_thinking_model(model)

    def _resolve_model(self, client: Any) -> str:
        names: list[str] = []
        self._capabilities = {}
        try:
            data = client.get(f"{self.base_url}/api/tags").json()
            for item in data.get("models", []) or []:
                name = str(item.get("name") or "")
                if not name:
                    continue
                names.append(name)
                self._capabilities[name] = list(item.get("capabilities") or [])
        except Exception as exc:
            log.warning("Ollama /api/tags failed: %s; trying configured models", exc)
        wanted = [n for n in (self.model, self.fallback_model) if n]
        if names:
            for model in wanted:
                for name in names:
                    if name == model or name.startswith(model) or model in name:
                        if name != self.model:
                            log.warning("Using fallback/available model %s (configured %s)", name, self.model)
                        return name
            log.warning("Configured models missing; using installed %s", names[0])
            return names[0]
        return wanted[0] if wanted else ""

    @staticmethod
    def _clean(data: dict) -> str:
        message = data.get("message") or {}
        text = str(data.get("response") or message.get("content") or "")
        return parse_final_response(text)


def get_llm_provider() -> Any:
    from app.core.config import get_settings

    s = get_settings()
    if s.app_env == "test" or s.llm_provider == "echo":
        return EchoLLM()
    return OllamaProvider(s.ollama_base_url, s.llm_model, s.llm_fallback_model)
