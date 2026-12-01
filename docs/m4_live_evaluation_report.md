# M4 live Indic language quality and reliability

Date: 2026-10-21  
Prompt: `sahaya_v1.1`  
Live model: `qwen3:4b` (Ollama, Q4_K_M)  
Dataset: `evaluation/datasets/indic_live_m4.json` version `m4.2-live`

This report does **not** overwrite `evaluation/baseline/` or `evaluation/results/m3_2026-10-21.md`. Historical M3 live scores remain 13/18 conversations and 17/22 turns.

Human-review cells are blank. No Hindi/Kannada quality improvement is claimed.

## 1. Verified implementation (code + this machine)

Inspected `backend/app/services/language/pipeline.py`, Settings, Git-tracked tests, and a live import of the providers.

| Component | Installed | Loaded in this run | What actually runs |
| --- | --- | --- | --- |
| IndicXlit (`ai4bharat.transliteration`) | no | no | Never. `_load()` returns `None` unless `LOAD_INDIC_WEIGHTS=true` **and** the package imports. |
| Transliteration | lexicon tables in `pipeline.py` | yes, when `TRANSLITERATION_ENABLED=true` and LID says romanized HI/KN/mix | Word-level dictionary. Path recorded as `lexicon`. |
| IndicTrans2 distilled 200M | transformers/torch present; **no local weights** (HF hub cache had no `indictrans` repos) | no | `IndicTrans2Provider._load_pair` uses `local_files_only=True`. Path C was not run. Ollama was **not** used as a stand-in for IndicTrans2. |
| Chat LLM | Ollama `qwen3:4b` | yes | `GENERATION_PATH=direct`: the model receives the **original user string**. |
| English hub MT | Ollama translator exists for Indic→English only | may run for routing/safety on non-English | English→Indic Ollama MT stays disabled. |

Original user text is stored on `LanguageResult.original_text` and was preserved on every snapshot in this run.

Routes:

- English (confident): `xlit_path=skipped_english`; no transliteration.
- Native HI/KN: `xlit_path=none`; no transliteration.
- Romanized HI/KN: lexicon map; original kept; LLM still sees original under `direct`.
- Errors/timeouts: Xlit/IndicTrans2 fail closed and return the original string. Ollama chat uses Settings timeout (90s). Device for missing Indic weights: not placed.

Passing mocked tests were not treated as evidence that IndicXlit or IndicTrans2 ran.

## 2. Frozen evaluation set

New file: `evaluation/datasets/indic_live_m4.json`. Separate from M1 baseline and M3.

Groups: English, native Hindi, native Kannada, romanized Hindi, romanized Kannada, code-mix, short/ambiguous, multi-turn. Each turn has `meaning_en` and criteria. Exact strings are not required.

## 3. Live path comparison

Same cases, same live model. API on port 8000 was left running; eval used scratch SQLite files under `evaluation/results/_scratch/`.

| Path | Meaning | Auto conversations | Auto turns | Errors | Mean latency (ms) |
| --- | --- | --- | --- | --- | --- |
| A | `TRANSLITERATION_ENABLED=false`, `GENERATION_PATH=direct` | 12/13 | 13/14 | 0 | 32621 |
| B | current transliteration (lexicon), `direct` | 13/13 | 14/14 | 0 | 34501 |
| C | IndicTrans2 translation-assisted | **not run** | — | — | — |

Path C skip reason: tokenizer load with `local_files_only=True` found no local files (transformers then reported it could not reach huggingface.co). No weights were downloaded. Ollama MT was not substituted.

`llm_input` was `original` on every live turn. Transliteration did not change the string sent to Qwen3.

The only automatic fail was path A `hi-roman-college`: the model returned `Hey there!` (10 characters), which missed `min_chars`. Path B produced a longer romanized reply on that case. That is a heuristic difference, not a speaker score.

Native-script Hindi and Kannada replies on both paths include broken or mixed-script wording (examples in `evaluation/results/m4_live_2026-10-21.md`). That is recorded as a quality problem, not as an IndicXlit gain.

`ok` used the greeting/ack shortcut (~10 ms) and did not call the LLM.

Raw rows: `evaluation/results/m4_live_2026-10-21.json`.

## 4. Human evaluation

Sheet: `evaluation/results/m4_live_human_review_2026-10-21.md`.

Dimensions (0–2): semantic fidelity, grammar/naturalness, emotional meaning, conversational relevance, language consistency. Plus `transliteration_effect`: added | removed | none | unclear.

All score cells are empty.

## 5. Pytest teardown

Evidence (bounded subprocess, API on :8000 not stopped):

- `tests/test_router.py` (sync): 8 passed in 0.02s, process **exited**.
- `tests/test_api.py::test_health` before fix: printed `1 passed in 0.08s` then **hung** until a 50s kill. Assertions had already succeeded.
- Cause: process-wide SQLAlchemy `AsyncEngine` / aiosqlite pool left open after pytest-asyncio function-scoped loops.
- Fix: `dispose_engine()` after each test in `tests/conftest.py`, plus `dispose_engine_sync()` in `pytest_sessionfinish`.
- After fix: `test_health` exited in 2.68s (returncode 0). Full suite **142 passed in 57.42s, returncode 0**.

Diagnostic helper: `evaluation/scripts/diagnose_pytest_teardown.py`.

## 6. Automated tests

`python -m pytest -q` → **142 passed** (mocked LLM, no weight downloads). Previous hang is no longer counted as a failure.

Deterministic M4 lexicon corpus (`run_m4_eval.py`) was already 7/7 and was not used as a live quality score.

A later M5 register repair (`evaluation/results/m5_register_2026-10-21.md`) rewrites thin English greetings and wrong-script native replies. It is **not** back-dated into the live table above.

## 8. 2026-10-22 re-run (path C operational)

Did **not** overwrite the 2026-10-21 live files. New files: `evaluation/results/m4_live_2026-10-22.md` and `.json`.

IndicTrans2 distilled 200M is on disk under `backend/data/mt/` (MIT mirrors of gated official Hugging Face ids). `generate(use_cache=False)` on CPU. IndicXlit still not installed. Ollama was not used as En→Indic MT.

| Path | Auto conversations | Auto turns | Errors | Mean latency | `llm_input` |
| --- | --- | --- | --- | --- | --- |
| A | 12/13 | 13/14 | 0 | 34659 ms | original 14/14 |
| B | 12/13 | 13/14 | 0 | 34625 ms | original 14/14 |
| C | 12/13 | 13/14 | 0 | 41725 ms | english_hub 8, original 6 |

Fails: A `mix-name-tech`; B and C `hi-native-exam-stress` (`क्या हुआ?`). Heuristics tied. Default `GENERATION_PATH` remains `direct`. Human sheet `evaluation/results/m4_live_human_review_2026-10-22.md` is blank.

## Unresolved

Limitations the report must keep:

- Human rubric is blank.
- IndicXlit is not installed.
- A/B/C automatic scores tied at 12/13. Direct generation still sends the original user string, so lexicon transliteration is not an MT quality win.
- Hash embeddings were used in the measured retrieval snippets, not BGE-M3.
- Some M3 cells fell through because Ollama returned nothing. Later repair behaviour is not back-dated.
- No ASR WER, no TTS MOS, no realtime voice.
- Hindi and Kannada fluency is not claimed.
- WHO and data.gov.in ingestion exists as an optional job. Normal chat does not need it.
- Scalability (several API workers, a job queue, a hosted vector database) is not implemented.
- This is not a diagnostic device.

Phrase-level auto checks can still mark a short-but-benign reply as fail.

## Files

- `evaluation/datasets/indic_live_m4.json`
- `evaluation/scripts/run_m4_live_eval.py`
- `evaluation/scripts/diagnose_pytest_teardown.py`
- `evaluation/results/m4_live_2026-10-21.md`
- `evaluation/results/m4_live_2026-10-21.json`
- `evaluation/results/m4_live_human_review_2026-10-21.md`
- `evaluation/results/m4_live_2026-10-22.md`
- `evaluation/results/m4_live_2026-10-22.json`
- `evaluation/results/m4_live_human_review_2026-10-22.md`
- `docs/m4_live_evaluation_report.md`
