# Frozen baseline (2026-10-21)

Do not overwrite these files when later experiments run. Copy a new dated directory under `evaluation/results/` instead.

## What was measured

Deterministic components only (Ollama was unreachable):

- Language identification (heuristic)
- Intent routing / RAG gating
- Inbound safety classification
- Hash-embedding retrieval on the seed KB
- Pytest suite

Not measured: generation quality, translation BLEU/COMET, ASR WER, TTS MOS, GPU memory, TTFT.

## How to reproduce

From the repo root, with the project venv:

```bash
.venv\Scripts\python.exe evaluation/baseline/run.py
.venv\Scripts\python.exe -m pytest -q
```

## Files

- `cases.json` — synthetic, non-sensitive fixtures
- `run.py` — baseline runner
- `results_2026-10-21.md` — captured output
