# Evaluation

Deterministic fixtures and a conversational runner. Do not overwrite `evaluation/baseline/`.

## Frozen baseline (M1)

```bash
python evaluation/baseline/run.py
python -m pytest -q
```

That snapshot lives in `evaluation/baseline/results_2026-10-21.md`. Later runs copy a new dated file under `evaluation/results/`.

## Milestone 3 conversation eval

Dataset: `evaluation/datasets/conversation_m3.json`  
Runner: `evaluation/scripts/run_conversation_eval.py`

```bash
python evaluation/scripts/run_conversation_eval.py
```

Use `--echo-only` if Ollama is down. The runner will not `ollama pull`.

It scores Echo always, and live `qwen3:4b` / configured fallback when `http://127.0.0.1:11434/api/tags` is reachable. Automatic checks are heuristics (substring, script, risk). Human 0–2 rubric dimensions are in the dataset JSON; leave those cells blank until a person rates them.

## Milestone 3.1 / M4

```bash
python evaluation/scripts/run_m4_eval.py
python evaluation/scripts/run_m4_live_eval.py
python evaluation/scripts/diagnose_pytest_teardown.py
python -m pytest -q
```

Deterministic M4 writes `evaluation/results/m4_YYYY-MM-DD.md`. Live Indic comparison writes `evaluation/results/m4_live_YYYY-MM-DD.md` and a blank human sheet. Leaves `evaluation/baseline/` and `evaluation/results/m3_2026-10-21.*` unchanged.

## Milestone 10 (paper numbers)

```bash
python evaluation/scripts/run_m10_report.py
```

Writes `evaluation/results/m10_YYYY-MM-DD.md`. Paper: `docs/paper.md`. Only copies numbers that already exist. Leaves `evaluation/baseline/` and `evaluation/results/m3_2026-10-21.md` unchanged.

## Limitations the report must keep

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
