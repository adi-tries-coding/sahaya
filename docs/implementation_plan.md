# Sahaya implementation plan

Derived from the Phase 0 audit (`docs/architecture_audit.md`). Work stays inside the existing FastAPI + Next.js repository.

## Five confirmed problems (highest impact)

1. **LLM configuration is not a single source of truth.** Docs describe Qwen3 8B/4B. Runtime, `.env`, and `.env.example` use `mistral:latest` for both primary and fallback. `max_context_tokens` is unused; temperature, timeout, and `num_predict` are hardcoded.
2. **Ordinary replies are structurally squeezed into templates.** The system prompt demands one or two sentences; greetings skip the model; failed parse/safety becomes `"Yeah?"`. That produces repetitive, disconnected chat even when a model is available.
3. **Model behavior is inferred from the model name string.** `"qwen3" in name` enables thinking mode. Non-English replies prefer Qwen3 even if Mistral is configured. Administrators cannot observe the active model except in debug timings.
4. **Multilingual path is incomplete.** IndicTrans2, IndicXlit, and IndicLID are documented but not installed. English-hub translation via Ollama is used for understanding; English→Indic restore is disabled; the language picker currently overrides confident English LID (one failing test).
5. **Safety and evaluation are English-regex thin.** `config/safety_lexicon.yaml` is unused. Outbound checks barely cover Hindi/Kannada assistant output. There is no frozen conversational/voice/translation benchmark. Voice is a stub.

## Milestone sequence

| ID | Milestone | Acceptance |
| --- | --- | --- |
| M1 | Phase 0 audit + frozen baseline | This document, architecture audit, `evaluation/baseline/` |
| M2 | Config, Ollama invocation, history, streaming | Docs/env/settings/runtime agree; fallback ≠ primary when both set; history budgeted; tests pass |
| M3 | Conversational prompt + regression tests | Versioned prompt; no `"Yeah?"` as universal failure; multi-turn test |
| M4 | Language adapters, LID, optional Xlit | Override semantics documented; EN/HI/KN LID tests; no auto-download |
| M5 | Direct vs translation-assisted generation | Feature flag; both pipelines keep original text |
| M6 | Multilingual safety + verified resources | YAML lexicon loaded; outbound HI/KN cases; crisis still YAML |
| M7 | Speech-to-text | Mic UI + local ASR adapter; text chat works if ASR missing |
| M8 | Text-to-speech | Speaker control; no autoplay of crisis text |
| M9 | Push-to-talk voice-to-voice | Coordinated pipeline; interrupt; no claimed realtime |
| M10 | Evaluation + paper | Repro scripts; paper filled only with measured numbers |

Do not start M7 while M2–M3 leave chat broken.

## Status after 2026-10-21

M1 complete. M2 landed in the same session:

- Settings now own temperature, timeout, keep-alive, `num_predict`, think mode, and context length.
- Default profile is `qwen3:4b` with fallback `mistral:latest` (must differ). Startup warns if they match.
- Ollama requests read Settings instead of hardcoded 2048/0.8/90s.
- Think mode uses `LLM_THINK=auto|on|off` plus Ollama `capabilities`, not only `"qwen3" in name`.
- History is budgeted from `max_context_tokens` (up to 12 turns).
- Versioned prompt `backend/app/prompts/sahaya_v1.txt`.
- Safety failure uses `fallback_reply()`; empty/reasoning uses a repair ask, not `"Yeah?"`.
- Confident English LID is not overridden by the language picker (API test green).
- Pytest: **78 passed**.

M3 landed in the same day:

- Conversational dataset `evaluation/datasets/conversation_m3.json` and runner `evaluation/scripts/run_conversation_eval.py`.
- Live vs Echo: conversations **13/18 vs 1/18**, turns **17/22 vs 2/22** (`evaluation/results/m3_2026-10-21.md`). Human rubric left blank.
- Style hint / Indic reply instruction no longer cap replies at “one or two short sentences.”
- Provider sends the full budgeted history.
- Context-retention, isolation, and parse-failure tests added. Pytest: **87 passed**.
- Empty Ollama `generate()` now uses the repair ask instead of Echo’s `Yeah?`.

M3.1/M4 (text + multilingual foundations, no speech):

- Memory provenance (A): journal rows are not loaded into chat; fabricated journal/earlier-life claims are rewritten; assistant guesses are not stored as user facts.
- Listen vs advice vs plan policy (B) guides the LLM; unsolicited numbered plans on listen turns are rewritten.
- Optional word-level IndicXlit adapter (C); original text preserved; no auto-download.
- IndicTrans2 (D) loads only with local weights and `LOAD_INDIC_WEIGHTS=true`. Default `GENERATION_PATH=direct`.
- YAML safety lexicon is loaded for EN/HI/KN inbound phrases and outbound forbidden strings (E).
- Pytest: **142 passed** (teardown hang fixed by disposing the SQLite engine). Deterministic M4 runner: transliteration 7/7, policy 4/4, safety/memory 8/8, generation-path 2/2.
- Live Indic comparison (`docs/m4_live_evaluation_report.md`): IndicXlit package not installed; lexicon path only; IndicTrans2 weights absent so path C skipped; Qwen3-4B path A 12/13 vs path B 13/13 heuristic conversations. Human rubric blank. Live M3 table left unchanged.

- M5 register follow-up: native-script misses, thin English greetings, and Latin glued onto HI/KN letters are rewritten (`evaluation/results/m5_register_2026-10-21.md`). Not a fluency claim.

M7 speech-to-text Phase 1 (2026-10-21):

- Courtyard mic button plus `GET /api/speech/status` and `POST /api/speech/transcribe`.
- `SpeechProvider` never downloads weights. `LOAD_ASR_WEIGHTS` stays false; faster-whisper is not instantiated unless a local `ASR_MODEL_PATH` already exists.
- When ASR is missing, status/transcribe return a typed-fallback result (not 500) and the text composer still works.
- This is not realtime voice-to-voice. M8 TTS and M9 push-to-talk are not started.
- Record: `evaluation/results/m7_stt_2026-10-21.md`. Live M3 and baseline tables were not overwritten.

M8 text-to-speech (2026-10-21):

- `POST /api/speech/speak` returns WAV from local Windows SAPI (`pyttsx3`).
- Courtyard **Listen** is click-to-play. `X-Sahaya-Autoplay: never`. Crisis replies are never autoplayed.
- Tests force `LOAD_TTS=false` so pytest does not require a speaker.

M9 push-to-talk (2026-10-22):

- Courtyard Voice records, transcribes, sends on the chat path, then speaks the reply.
- Stop interrupts playback. Crisis replies still never autoplay.
- Not realtime. Typed chat is unchanged.
- Record: `evaluation/results/m9_ptt_2026-10-22.md`.

M10 evaluation + paper (2026-10-22):

- Paper: `docs/paper.md`. Tables cite frozen files only. Human rubric still blank.
- Repro: `python evaluation/scripts/run_m10_report.py` → `evaluation/results/m10_YYYY-MM-DD.md`.
- Does not overwrite `evaluation/baseline/` or `evaluation/results/m3_2026-10-21.md`.
- Path C ran on 2026-10-22 from local IndicTrans2 distilled 200M. Automatic A/B/C all 12/13. Default `GENERATION_PATH` stays `direct`.

Sequence M1–M10 is landed on this laptop. IndicTrans2 weights are local under `backend/data/mt/`. IndicXlit still not installed (fairseq/Python 3.13). Register now runs after restore (`evaluation/results/m5_register_2026-10-22.md`). Path C re-run after that fix stayed 12/13 (`evaluation/results/m4_live_2026-10-22-0136.md`). Teacher demo card: `docs/demo.md` (site on **http://localhost:3001**). Remaining research work is human scoring or ASR WER if a labelled speech set exists.

1. Extend `Settings` with `llm_temperature`, `llm_timeout_seconds`, `llm_keep_alive`, `llm_num_predict`, `llm_think` (`auto|on|off`), `llm_fallback_model` validation.
2. Align `.env.example`, `docs/models.md`, `docs/architecture.md`, README: small profile `qwen3:4b` + fallback `mistral:latest`; large profile `qwen3:8b` + fallback `qwen3:4b`.
3. Provider reads Settings; log active model; never silently match fallback to primary without a warning.
4. Token/char budget for history from `max_context_tokens`.
5. Restore message-language-wins when LID is confident English (fix failing API test).
6. Run `pytest -q`.

## Explicit non-goals for M2

- Downloading IndicTrans2 or ASR weights
- Fine-tuning
- Deleting the unused `backend/services` tree (document only)
- Clinical claims
- Paid APIs

## Research question (working)

Does direct multilingual generation or translation-assisted processing provide better conversational quality and semantic fidelity for English, Hindi, and Kannada support conversations, especially romanized and code-mixed input, under local hardware constraints?

Measured (heuristics only): 2026-10-21 A 12/13 vs B 13/13 (C not run). 2026-10-22 A/B/C each 12/13 (`evaluation/results/m4_live_2026-10-22.md`); C used `english_hub` on 8/14 turns and was slower (41.7 s vs ~34.7 s). Human rubric blank. Heuristics do not rank a winner.
