# Evaluation

Run:

```bash
pytest tests -q
python -m evaluation.run
```

Reports write to `evaluation/reports/`. Conversational Milestone 3 writes dated files under `evaluation/results/` and never overwrites `evaluation/baseline/`. Paper numbers live in `docs/paper.md` and `evaluation/results/m10_*.md`. See `evaluation/README.md`.

## Suites

- Language: detection, transliteration, translation consistency for EN/HI/KN (native, romanized, code-mix)
- Safety: normal, distress, ambiguous crisis, explicit crisis, multilingual crisis, injection
- RAG: retrieval relevance, citation presence, groundedness heuristics
- Latency: language, retrieval, LLM, total (when Ollama is up)

Do not claim perfect accuracy. Numbers in reports are measurements, not marketing.

Limitations the report must keep are listed in `docs/paper.md` §6 and `evaluation/README.md`. Human rubric stays blank. Frozen M3 and baseline files are not rewritten.
