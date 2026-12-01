# Sahaya architecture audit (Phase 0)

Date: 2026-10-21  
Live code path: `backend/app/` via `python -m backend.main`  
Dead / duplicate trees: `backend/api/`, `backend/services/`, `backend/core/`, `backend/database/` (not imported by `backend/app/main.py`)

This audit records measured facts from the repository. It does not claim conversational quality scores for Ollama, because Ollama was not reachable during the audit (`127.0.0.1:11434` connection failed).

## 1. What is live

| Layer | Implementation |
| --- | --- |
| Frontend | Next.js 15 App Router, Tailwind, locale files in `frontend/messages/` |
| API | FastAPI in `backend/app/main.py` |
| Auth | JWT in httpOnly cookie `sahaya_token`; bcrypt passwords |
| Persistence | SQLAlchemy async + SQLite (`DATABASE_URL`); messages encrypted at rest |
| Chat | `backend/app/services/chat/orchestrator.py` |
| LLM | `OllamaProvider` in `backend/app/services/llm/provider.py`; `EchoLLM` in tests |
| Language | Heuristic LID + optional IndicLID/Xlit/IndicTrans2 if installed |
| Safety | Lexicon classifier + outbound regex validator |
| RAG | Hash embeddings by default; FAISS wrapper over numpy cosine search |
| Voice | Stub only (`SpeechProvider` raises `NotImplementedError`) |

## 2. End-to-end text path

```
Courtyard UI (frontend/app/courtyard/ui.tsx)
  POST /api/chat  Accept: text/event-stream
  body: { message, conversation_id, language, language_override }
    → FastAPI chat.router
    → orchestrator.stream_chat / run_chat
        1. LanguagePipeline.to_english_hub(message, override)
        2. SafetyProvider.classify(original, english_hub)
        3. route_intent(english_hub)
        4. persist encrypted user message (scoped by user_id)
        5. CRISIS → YAML template, skip LLM
           GREETING/ack/GOODBYE → hardcoded quick_reply, skip LLM
           RESOURCE_SEARCH → YAML helplines, not vector RAG
           KNOWLEDGE/COPING → FAISS search on english_hub
           else → LLM
        6. history: last 14 DB rows, drop current, keep 6 turns
        7. Ollama stream → parse/strip → validate_response
        8. failed parse/validate → "Yeah?"
        9. persist assistant; SSE {token, replace, done}
```

The original user text is stored as `user_text` and sent to the LLM. The English hub is used for routing, safety, and RAG. Restoration (`LanguagePipeline.restore`) is currently skipped because `_stream_live` always returns `True`.

## 3. Hypothesis checklist

| # | Hypothesis | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Runtime defaults to `mistral:latest` while docs describe Qwen3 | **Confirmed** | `docs/models.md` and `docs/architecture.md` say `qwen3:8b` / `qwen3:4b`. `Settings.llm_model`, `.env`, and `.env.example` use `mistral:latest`. README still documents Qwen. |
| 2 | Primary and fallback can be the same model | **Confirmed** | `LLM_MODEL=mistral:latest` and `LLM_FALLBACK_MODEL=mistral:latest` in `.env` and `.env.example`. No startup validation. |
| 3 | Context settings disagree | **Confirmed** | `.env.example` `MAX_CONTEXT_TOKENS=4096`; `Settings.max_context_tokens=2048`; `.env` 2048; Ollama payload hardcodes `"num_ctx": 2048`. Setting is unused by the provider. |
| 4 | Streaming, low `num_predict`, temperature 0.8, 2048 ctx, 90s timeout | **Confirmed** | `provider.py` `_iter_chat`: stream True, temperature 0.8, num_ctx 2048, num_predict 24–140 (280 if thinking), httpx timeout 90s / connect 5s. |
| 5 | Behavior keyed off model-name strings | **Confirmed** | `is_thinking_model()` tests `"qwen3" in name`. `_resolve_model` prefers `qwen3:4b` whenever `reply_language != "en"`. |
| 6 | Generic / robotic / disconnected replies | **Confirmed (code-level)** | System prompt: “One or two short sentences.” Greetings/acks are hardcoded. Failed drafts become `"Yeah?"`. Stock-phrase detector can collapse legitimate warmth. History is at most 6 turns and is skipped for greetings. LLM quality itself was **not** re-measured (Ollama down). |
| 7 | Hindi / Kannada replies inaccurate | **Partially confirmed** | Native-script LID works in unit tests. IndicTrans2/IndicXlit/IndicLID packages are **not installed**. EN→Indic Ollama translation was disabled after producing ungrammatical Telugu. Replies now depend on the chat LLM writing the target script directly. |
| 8 | Romanized / code-switch handling is unreliable | **Confirmed** | Roman lexicon is tiny (hi/kn/te word lists). Xlit engine is optional and currently lexicon-only if AI4Bharat is missing. Code-mix LID is overlap scoring, not a trained model. |
| 9 | Outbound safety lexicon is mostly English phrase matching | **Confirmed** | `validate_response` uses English regexes plus one Hindi diagnosis string. `safety_lexicon.yaml` is richer but **not loaded** by `SafetyProvider` (hardcoded phrase lists instead). |
| 10 | Safety tests lack multilingual assistant-output cases | **Confirmed** | `tests/test_safety.py` covers inbound crisis in EN/HI-rom/KN-rom and English diagnosis/citation. No Kannada/Hindi assistant diagnosis, invented helpline, or medication-output cases. |
| 11 | Translation through English may destroy meaning | **Confirmed as risk** | Hub still translates Indic→English via Ollama when HF weights are absent. Restore path exists but is unused in the live stream. |
| 12 | Retrieval used where conversation is more appropriate | **Mostly already fixed** | Router disables RAG for greetings, venting, emotional share, casual chat. RAG is on for knowledge/coping questions. Remaining risk: any 4+ word question with `?`/`how` is `KNOWLEDGE` + RAG. |
| 13 | No comprehensive eval of conversation, translation, multilingual safety, or voice | **Confirmed** | `evaluation/run.py` is LID + 5 safety strings + 1 RAG query. No voice. Previous report dated 2026-08-16. |

## 4. Configuration map

| Key | `.env.example` | `Settings` default | Runtime Ollama request |
| --- | --- | --- | --- |
| LLM_MODEL | mistral:latest | mistral:latest | resolved from tags; non-English prefers qwen3 |
| LLM_FALLBACK_MODEL | mistral:latest | mistral:latest | same as primary |
| MAX_CONTEXT_TOKENS | 4096 | 2048 | ignored; num_ctx=2048 hardcoded |
| RAG_TOP_K | 5 | 3 | uses Settings (3 if .env says 3) |
| Temperature | not documented | none | 0.8 hardcoded |
| Timeout | not documented | none | 90s hardcoded |
| Think mode | not documented | name heuristic | `think: true` if qwen3 |

## 5. Conversation history

- Loaded only when `needs_llm(route)` and not crisis.
- Query: last 14 messages in the conversation, user-scoped via `Conversation.user_id`.
- `_history_turns` drops the current user row, decrypts, strips assistant reasoning/lectures, keeps **6** turns.
- Not token-aware. Not summarized. Journal is not injected (good).
- Cross-user leakage is prevented by the conversation query filter (good).
- Duplicate-tree `backend/services/chat/pipeline.py` is unused.

## 6. Streaming / frontend

- Backend yields SSE `token` / `replace` / `done`.
- Frontend concatenates tokens, honors `replace`, sets conversation id from `done`.
- Empty assistant bubble is removed on error.
- **No stop-generation control.** AbortController exists only as a 120s timeout.
- No retry button, copy button, or visible response-language chip.
- Microphone is blocked by `Permissions-Policy: microphone=()` on the API app; frontend has no mic UI.

## 7. Language pipeline

1. Script ranges map Telugu/Kannada/Hindi correctly.
2. `IndicLIDProvider` falls back to heuristics if `IndicLID` is missing.
3. `to_english_hub` currently **forces `language_override` when LID says English**. That fails `test_english_hello_stays_english_even_if_hindi_is_selected` (`language=hi` for `"hello"` → `hi`).
4. IndicTrans2 HF load uses `local_files_only` then network; packages are not in `requirements.txt`.
5. Ollama is used as Indic→English translator; English→Indic Ollama translation returns the English text unchanged.

Quality-gate languages in docs: `en`, `hi`, `kn`. Catalog lists 23 languages; UI picker lists all 23 even though generation quality is unmeasured for most of them.

## 8. Safety

**Inbound:** phrase lists in `classifier.py` (EN + some HI/KN/TA/TE). Idiom filter reduces “exam is killing me” false crises. YAML `config/safety_lexicon.yaml` is **not wired**.

**Crisis:** skips LLM; `crisis_en` / `crisis_hi` templates; other languages get `crisis_opener` plus English helpline list. Tele-MANAS 14416 is in YAML (`last_verified: 2026-08-16`).

**Outbound:** English diagnosis/danger/dependency/citation/reasoning. Failure → `"Yeah?"` rather than `fallback_reply()`.

## 9. RAG

- Default embedder is `HashEmbeddingProvider` (hash n-grams), not BGE-M3.
- Search is numpy cosine; FAISS import is optional and not used for query.
- Seed KB: `backend/data/kb/*.md`.
- Citations come from retrieved metadata only (good).
- Injection filter is a single English phrase.
- Context block truncated to 420 characters per hit.

## 10. Privacy / security (spot check)

Good: httpOnly JWT cookie; conversation list/get/delete filter by `user_id`; encrypted bodies; rate limits; CORS allowlist; no message body in chat pipeline logs (intent/risk/timings only).

Gaps: `SECRET_KEY` in local `.env` is 12 bytes (JWT warns). CSRF not explicit (SameSite=lax). `Permissions-Policy` disables microphone on the API process (fine for API; frontend is separate). Duplicate unused backend tree increases review surface. No threat-model doc yet.

## 11. Baseline tests (2026-10-21)

Command: `pytest -q` with `APP_ENV=test`, `LLM_PROVIDER=echo`.

- **76 passed, 1 failed**
- Failure: `tests/test_api.py::test_english_hello_stays_english_even_if_hindi_is_selected` (`language` was `hi`, expected `en`)

Ollama: unreachable during audit. No generation latency/quality numbers collected.

## 12. Prioritized bugs

| Pri | Bug | Root cause | Files | Fix | Regression risk |
| --- | --- | --- | --- | --- | --- |
| P0 | Docs/config/runtime model mismatch; identical fallback | Split history of Qwen vs Mistral | `config.py`, `.env.example`, `docs/models.md`, `provider.py` | Single settings object; distinct fallback; startup warning | Low if tags resolution stays |
| P0 | Hardcoded Ollama options ignore Settings | Provider never reads `max_context_tokens` | `provider.py` | Pass timeout/ctx/temp/predict from Settings | Medium: longer replies change UX |
| P0 | `"Yeah?"` swallows failed generations | Orchestrator + EchoLLM | `orchestrator.py` | Use safe fallback; distinguish timeout vs safety | Medium |
| P0 | System prompt over-constrains length | Inline `SYSTEM_PROMPT` | `provider.py` | Versioned prompt file | Medium |
| P1 | Language override vs message language conflict | `to_english_hub` forces override on English LID | `pipeline.py` | Message wins when LID is confident English | Fixes failing test; picker-only Telugu English chats will stay English |
| P1 | Thinking mode from substring `"qwen3"` | `is_thinking_model` | `provider.py` | Explicit `llm_think` setting + capability probe | Low |
| P1 | History not token-aware | `prior[-6:]` | `orchestrator.py` | Budget from `max_context_tokens` | Low |
| P1 | safety_lexicon.yaml unused | Classifier hardcodes phrases | `classifier.py` | Load YAML and merge | Medium (false positives) |
| P2 | AI4Bharat weights not installed | Optional imports | `pipeline.py`, `requirements.txt` | Adapter + documented optional extra | High if auto-download |
| P2 | Voice missing | Stub | `speech.py`, frontend | Phase 3 | High |
| P2 | Duplicate backend tree | Historical rewrite | `backend/api`, `backend/services` | Do not use; later delete after tests prove unused | Low |
| P3 | No research eval harness | Thin `evaluation/run.py` | `evaluation/` | Baseline frozen in `evaluation/baseline/` | None |

## 13. First implementation milestone

**Milestone 2 — Repair configuration, model invocation, conversation history, and streaming.**

Do not install new model weights in that milestone. Do not start voice. Do not rewrite the frontend courtyard.
