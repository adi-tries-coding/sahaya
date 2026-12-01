# Architecture

Sahaya is an English-hub multilingual mental-health **support** assistant. It does not diagnose or provide emergency care. Paper numbers: `docs/paper.md`.

## Components

- **Frontend:** Next.js App Router, Tailwind, next-intl. Auth screens lead to chat, tools, journal, mood.
- **API gateway:** FastAPI. JWT httpOnly cookies, rate limits, structured errors, OpenAPI.
- **Language layer:** heuristic LID (optional IndicLID wrap); lexicon transliteration (IndicXlit package is not installed on Python 3.13); IndicTrans2 distilled 200M when `LOAD_INDIC_WEIGHTS=true` and local files exist. Default `GENERATION_PATH=direct`.
- **Safety layer:** lexicon + classifier on original and English text; crisis templates from YAML; output validator.
- **RAG:** hash n-gram embeddings by default (tests and this laptop). Sentence-transformer/BGE-M3 only if `EMBEDDING_PROVIDER=bge` and weights are already local. FAISS wrapper over numpy cosine search; citations only from retrieved chunks.
- **Live ingestion (optional job):** WHO GHO OData and data.gov.in exist as a separate ingestion path. Normal chat does not need that job; replies use local KB files and YAML helplines.
- **LLM:** `LLMProvider` with `OllamaProvider`. Default local profile `qwen3:4b` with fallback `mistral:latest`. Larger profile `qwen3:8b` / `qwen3:4b`. Echo fallback if Ollama is down. Options come from Settings (`max_context_tokens`, temperature, timeout, think mode).
- **Database:** PostgreSQL in Docker; SQLite for local development.
- **Wellness:** breathing, grounding, mood, journal as independent modules.
- **Speech (optional):** local STT (`faster-whisper`) and TTS (`pyttsx3`). Push-to-talk is transcribe → chat → speak, with interrupt. Not realtime. Crisis replies are never autoplayed.

## Data flow (chat)

```text
User
 → Next.js
 → POST /api/chat
 → language detect / optional lexicon xlit / English hub (IndicTrans2 if translation-assisted)
 → risk classify (original + English)
 → CRISIS: YAML template + helplines (no free-form LLM)
 → else: embed → FAISS → LLM (original text when `GENERATION_PATH=direct`)
 → safety validate
 → restore via IndicTrans2 only on translation-assisted turns; register after restore
 → JSON {response, language, risk_level, sources, suggested_tools}
```

Retrieved documents are **untrusted**. Prompt injection in sources must not override system instructions.

## GPU split (8 GB VRAM)

- GPU: Ollama Qwen3 quantized
- CPU: LID, lexicon xlit, IndicTrans2-dist-200M, hash embeddings (BGE-M3 not loaded)

Do not load IndicTrans2-1B at the same time as the chat LLM on 8 GB VRAM.

## Privacy

Message bodies are not logged by default. Journal/mood/message fields can be encrypted at rest. Long-term memory is opt-in. Users can delete conversations.

## Scalability (not implemented in MVP)

Load balancer → multiple FastAPI workers → job queue → model workers → Postgres + vector store. The provider interfaces exist so inference engines can be swapped without rewriting the app.
