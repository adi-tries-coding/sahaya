# Indic language adapters (M4)

Inspected against current official AI4Bharat repositories and this laptop.

Python: **3.13.3**. `torch` 2.7.1 CPU and `transformers` 4.54.1 are installed.

Runtime never downloads weights. `LOAD_INDIC_WEIGHTS` must be true **and** files must already exist under `backend/data/mt/`.

## IndicXlit

Source: https://github.com/AI4Bharat/IndicXlit

- Word-level transformer. Official package: `ai4bharat-transliteration` (`XlitEngine`).
- License: MIT.
- Official pip still **fails on Python 3.13** (`fairseq` missing `version.txt`). A second Python was not added.
- This laptop now loads **IndicXlit v1.0** from local CTranslate2 files under `backend/data/xlit/` when `LOAD_INDIC_WEIGHTS=true` (`xlit_path=indicxlit`). Tests keep the flag false and stay on the lexicon.
- Direct generation still sends the original user string. This is not an MT quality win.

Sahaya rules:

- The original user string is always stored as `LanguageResult.original_text`.
- Confident English is not transliterated (`xlit_path=skipped_english`).
- Code-mix keeps English words, names, and technical terms.
- `TRANSLITERATION_ENABLED=false` skips the adapter.

## IndicTrans2

Source: https://github.com/AI4Bharat/IndicTrans2

Official Hugging Face ids `ai4bharat/indictrans2-*-dist-200M` are MIT-licensed but **gated** (401 without an accepted HF access form). This laptop stored ungated MIT mirrors into the canonical folder names:

| Direction | Local folder | Mirror used |
| --- | --- | --- |
| Indic→En | `backend/data/mt/indictrans2-indic-en-dist-200M` | `benfranklinms/indictrans2-indic-en-dist-200M` |
| En→Indic | `backend/data/mt/indictrans2-en-indic-dist-200M` | `naklitechie/indictrans2-en-indic-dist-200M` |

`IndicTransToolkit` did not build on Windows (needs MSVC for Cython). Inference prefixes `{src_flores} {tgt_flores} {text}`, runs `generate(use_cache=False)` (transformers 4.54 Cache API), and converts Kannada/other scripts through `indic-transliteration` when the toolkit is missing.

Smoke test on this laptop (not a published metric): Hindi and Kannada both round-tripped to a different string in the expected script.

`GENERATION_PATH`:

- `direct` (default): original message → multilingual LLM. Used for the courtyard demo.
- `translation_assisted`: original → optional xlit → IndicTrans2 English hub → LLM → restore. Path C on 2026-10-22.

Live heuristics (`evaluation/results/m4_live_2026-10-22.md`): A/B/C each **12/13** conversations. Path C used `english_hub` on 8/14 turns. Ollama was **not** used as En→Indic MT. Human rubric blank.

## What was not installed

`ai4bharat-transliteration` (fairseq) and IndicLID-BERT. IndicTransToolkit (Cython). Official gated Hugging Face snapshots (mirrors used instead).
