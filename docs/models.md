# Models and licenses

Hugging Face availability does not imply a permissive license. Defaults below are open-weight and documented.

| Component | Default | License | Notes |
| --- | --- | --- | --- |
| LLM (small) | Qwen3-4B via Ollama (`qwen3:4b`) | Apache 2.0 | Default local profile. Fallback must be a different tag (`mistral:latest`). |
| LLM (large) | Qwen3-8B via Ollama (`qwen3:8b`) | Apache 2.0 | Use when VRAM allows. Fallback `qwen3:4b`. Do not use Qwen2.5-3B (non-Apache). |
| Translation | IndicTrans2 distilled 200M En↔Indic | MIT | 1B variants not loaded with the chat LLM on 8 GB VRAM |
| Transliteration | IndicXlit (`ai4bharat-transliteration`) | MIT | Roman ↔ native for 21 Indic languages |
| Language ID | IndicLID-FTR / IndicLID-BERT | MIT | Native + romanized Indic |
| Embeddings | BAAI/bge-m3 | MIT | 1024-d multilingual |
| Safety classifier | Hybrid lexicon + lightweight encoder | MIT / Apache | Lexicon is first-line high recall |
| Vector store | FAISS | MIT | Local files under `data/faiss/` |

Not used (license or cost): OpenAI, Anthropic, Gemini paid APIs, Llama 3.x (gated), Gemma as default (gated), Pinecone.

WHO GHO and data.gov.in data remain those publishers' content; Sahaya stores retrieval metadata and citations.

Voice (demo laptop): `faster-whisper` tiny STT and `pyttsx3` TTS. No WER/MOS table. Not realtime.
