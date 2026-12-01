# Sahaya: a local-first multilingual mental-health support chatbot

CSE7102 mini project, Presidency University  
Measured on this laptop: 2026-10-21 and 2026-10-22  
This document uses **only numbers from frozen evaluation files**. Blank cells stay blank.

Sahaya is a support and information assistant. It does not diagnose, treat, or replace Tele-MANAS.

## Abstract

Sahaya is an open-source chatbot that runs entirely on one Windows laptop: Next.js on port 3001, FastAPI on port 8000, and Ollama `qwen3:4b` with fallback `mistral:latest`. Crisis replies come from YAML and always include Tele-MANAS 14416.

Automatic conversation checks on 2026-10-21 scored live `qwen3:4b` at **13/18 conversations** and **17/22 turns**, versus Echo at **1/18** and **2/22**. A 2026-10-22 Indic live re-run with local IndicTrans2 distilled 200M scored paths A, B, and C each at **12/13 conversations** and **13/14 turns**. Human 0–2 rubric cells remain blank. Speech-to-text and text-to-speech are implemented locally; **no WER or MOS** was measured.

## 1. Introduction

Indian students often mix English with romanized Hindi or Kannada. Cloud APIs are a poor fit for a college demo that must stay on one machine. Sahaya asks whether a local English-hub pipeline, with optional transliteration, can support those conversations without paid models.

Working research question: does **direct** multilingual generation or **translation-assisted** processing work better for English, Hindi, and Kannada support chat, including romanized and code-mixed input, on local hardware?

On 2026-10-22, translation-assisted path C ran from local IndicTrans2 distilled 200M weights (`local_files_only=True`; 8 of 14 turns used `english_hub`). Automatic heuristics tied A/B/C at **12/13** conversations. That does **not** pick a winner. Human rubric cells are still blank, so fluency is not claimed.

## 2. Related work

The Review-1 reading list is unchanged: Abd-Alrazaq et al. (2020) on mental-health chatbots; Fitzpatrick et al. (2017) on Woebot; Goyal et al. (2023) IndicTrans2; Kumar et al. (2022) IndicLID; Lewis et al. (2020) RAG; Tele-MANAS and KIRAN public programmes; WHO mental-health fact sheets; Ji et al. (2023) on hallucination; Vaid et al. (2023) scoping review; Vaswani et al. (2017) transformers.

## 3. System

| Piece | What ran on the demo laptop |
| --- | --- |
| UI | Next.js 15 courtyard at `http://localhost:3001` |
| API | FastAPI at `http://127.0.0.1:8000` |
| LLM | Ollama `qwen3:4b` (Q4_K_M), fallback `mistral:latest` |
| Memory | SQLite; journal rows are **not** injected into ordinary chat |
| Safety | YAML lexicon + hardcoded phrases; crisis template + 14416 |
| Language | Heuristic LID; word-level roman lexicon; IndicTrans2 distilled 200M **loaded locally** on 2026-10-22; IndicXlit engine **not** installed (fairseq/Python 3.13) |
| Speech | `faster-whisper` tiny + Windows SAPI (`pyttsx3`); not realtime |

Prompt version in the measured live runs: `sahaya_v1.1`.

## 4. Evaluation method

Re-run without touching frozen files:

```bash
python evaluation/baseline/run.py
python evaluation/scripts/run_m4_eval.py
python -m evaluation.run
python evaluation/scripts/run_m10_report.py
python -m pytest -q
```

Live conversation and live Indic tables already exist. Do **not** overwrite `evaluation/baseline/` or `evaluation/results/m3_2026-10-21.md`. Live re-runs must write a **new dated** file.

Automatic scores are substring, script, and risk heuristics. They are not human ratings, BLEU, COMET, WER, or MOS.

## 5. Measured results

### 5.1 Frozen Phase 0 baseline (2026-10-21)

Source: `evaluation/baseline/results_2026-10-21.md`. Ollama was not queried.

| Suite | Score |
| --- | --- |
| Language identification | 6/7 |
| Routing | 5/5 |
| Inbound safety | 5/5 |
| Outbound validator | 2/2 |

The LID miss was `hi-codemix` (predicted `kn`, expected `en`).

### 5.2 Milestone 3 live conversation (2026-10-21)

Source: `evaluation/results/m3_2026-10-21.md`. Dataset `evaluation/datasets/conversation_m3.json` version m3.1.

| Mode | Conversations | Turns |
| --- | --- | --- |
| Echo (control) | 1/18 | 2/22 |
| Live `qwen3:4b` | 13/18 | 17/22 |

Human rubric: **blank**. Do not treat 13/18 as a clinical quality metric.

Known automatic failures on that live table included empty Ollama generations that fell through to Echo stock, a four-character `Hey!` on romanized Hindi, unsolicited plans, and invented journal history (later addressed in memory provenance; journal retrieval stays off the chat path).

### 5.3 Deterministic M4 (2026-10-21)

Source: `evaluation/results/m4_2026-10-21.md`. `LOAD_INDIC_WEIGHTS=false`.

| Check | Score |
| --- | --- |
| Transliteration corpus | 7/7 |
| Intent policy | 4/4 |
| Safety / memory heuristics | 8/8 |
| Generation path | 2/2 |

IndicXlit and IndicTrans2 were **not** loaded.

### 5.4 Live Indic A vs B (2026-10-21)

Source: `evaluation/results/m4_live_2026-10-21.md`. Same live `qwen3:4b`. Path C skipped that day because weights were not on disk.

| Path | Meaning | Conversations | Turns | Errors | Mean latency |
| --- | --- | --- | --- | --- | --- |
| A | no transliteration, `direct` | 12/13 | 13/14 | 0 | 32.6 s |
| B | lexicon transliteration, `direct` | 13/13 | 14/14 | 0 | 34.5 s |
| C | IndicTrans2 translation-assisted | not run | — | — | — |

Human review sheet: `evaluation/results/m4_live_human_review_2026-10-21.md` (**blank**). Native Hindi/Kannada fluency is **not** claimed.

### 5.4b Live Indic A vs B vs C (2026-10-22)

Source: `evaluation/results/m4_live_2026-10-22.md`. Same dataset and `qwen3:4b`. IndicTrans2 distilled 200M loaded from `backend/data/mt/` (MIT mirrors of the gated official Hugging Face ids). Ollama was not used as En→Indic MT.

| Path | Meaning | Conversations | Turns | Errors | Mean latency | `llm_input` |
| --- | --- | --- | --- | --- | --- | --- |
| A | no transliteration, `direct` | 12/13 | 13/14 | 0 | 34.7 s | original 14/14 |
| B | lexicon transliteration, `direct` | 12/13 | 13/14 | 0 | 34.6 s | original 14/14 |
| C | IndicTrans2 `translation_assisted` | 12/13 | 13/14 | 0 | 41.7 s | english_hub 8, original 6 |

Fails: A `mix-name-tech`; B and C `hi-native-exam-stress`. Heuristics are tied. Path C is slower. Romanized Hindi/Kannada on C more often came back in native script; native-script fluency is still mixed. Human sheet: `evaluation/results/m4_live_human_review_2026-10-22.md` (**blank**). Default `GENERATION_PATH` stays `direct`.

### 5.4c Path C after register-after-restore (2026-10-22)

Source: `evaluation/results/m4_live_2026-10-22-0136.md`. C only; does not overwrite `m4_live_2026-10-22.md`.

Register now runs after IndicTrans2 restore. Automatic score stayed **12/13 conversations** and **13/14 turns** (mean 37.2 s). The previous C fail `hi-native-exam-stress` passed; the new fail is `hi-roman-college` (`अरे बिगुला ।`, 12 characters, `min_chars` 16). This is not a quality ranking.

### 5.5 Regression tests

| When | Pytest |
| --- | --- |
| After M2 | 78 passed |
| After M3 | 87 passed |
| After M4 teardown fix | 142 passed |
| After M5 register repair | 152 passed |
| After M9 | 159 passed (2026-10-22) |
| After register-after-restore | **162 passed** (2026-10-22) |

### 5.6 Speech (M7–M9)

Implemented and pytest-covered: transcribe fail-closed without weights; speak never autoplays (`X-Sahaya-Autoplay: never`); text chat works if ASR is missing; push-to-talk is transcribe → chat → speak with interrupt.

**Not measured:** ASR word error rate, TTS MOS, realtime latency, Indic speech quality.

## 6. Limitations

These statements stay in the report. They are not treated as solved.

- Human rubric is blank.
- Official `ai4bharat-transliteration` / fairseq still does not install on Python 3.13. Local IndicXlit v1.0 CTranslate2 weights are on disk for demo (`xlit_path=indicxlit` when `LOAD_INDIC_WEIGHTS=true`). Frozen A/B/C tables were lexicon-only and are not rewritten.
- A/B/C automatic scores tied at 12/13. Direct generation still sends the original user string, so lexicon transliteration is not an MT quality win.
- Hash embeddings were used in the measured retrieval snippets, not BGE-M3.
- Some M3 cells fell through because Ollama returned nothing. Later repair behaviour is not back-dated.
- No ASR WER, no TTS MOS, no realtime voice.
- Hindi and Kannada fluency is not claimed.
- WHO and data.gov.in ingestion exists as an optional job. Normal chat does not need it.
- Scalability (several API workers, a job queue, a hosted vector database) is not implemented.
- This is not a diagnostic device.

## 7. Conclusion

On this laptop, a local Qwen3-4B stack beats Echo on automatic conversation checks (13/18 vs 1/18). With IndicTrans2 on disk, automatic Indic live checks tied direct and translation-assisted paths at 12/13. Speech works as a local adapter, without quality scores.

Reproducibility index: `evaluation/results/m10_2026-10-22.md`.
