# M3.1 / M4 evaluation report

Date: 2026-10-21  
Prompt: `sahaya_v1.1`  
Code checks: `python -m pytest -q` → **138 passed**  
Deterministic runner: `evaluation/scripts/run_m4_eval.py` → `evaluation/results/m4_2026-10-21.md`

Historical M3 live scores are unchanged in `evaluation/results/m3_2026-10-21.md` (live 13/18 conversations, 17/22 turns). The frozen baseline under `evaluation/baseline/` was not overwritten. Human rubric cells remain blank.

The empty-Ollama fallback (`I missed that…` instead of Echo `Yeah?`) is a **post-M3** change. It is not part of the scored M3 table.

## Tests run (in order)

1. Existing unit/integration suite, plus A–E tests: **138 passed**.
2. Memory provenance and privacy: `tests/test_memory_provenance.py` (journal still absent from chat).
3. Conversational intent: `tests/test_intent_policy.py`.
4. Transliteration corpus: 7/7 on the lexicon/word-level path (`evaluation/datasets/transliteration_m4.json`).
5. Direct vs translation-assisted: `GENERATION_PATH=direct` is the default. Translation-assisted is wired but not scored live because IndicTrans2 weights were not loaded.
6. Multilingual safety: Hindi/Kannada diagnosis strings, YAML lexicon crisis phrases, romanized/code-mixed crisis on the original text, invented numbers, medication phrasing.

## Adapter availability

| Component | This machine |
| --- | --- |
| Python | 3.13.3 |
| `ai4bharat.transliteration` | not installed (no auto-install) |
| IndicTrans2 distilled 200M | not loaded (`LOAD_INDIC_WEIGHTS=false`, local_files_only) |
| Live Qwen3-4B | not re-queried for M4 |

Transliteration used the lexicon path. That is not an IndicXlit quality claim. Native-script output has not been reviewed by proficient speakers.

## Known limitations

Paper limitations that stay in the report: `docs/paper.md` §6. This M4 snapshot does not install IndicXlit, does not score BGE-M3, does not fill the human rubric, and does not back-date later empty-Ollama repair into M3.

- Native-script Hindi/Kannada chat quality is still unmeasured with a live model in M4.
- Word-level lexicon coverage is small; informal romanizations outside the table stay Latin.
- `ai4bharat-transliteration` was not installed (Python 3.13 / no-download rule).
- Translation-assisted generation is comparable in code, not in BLEU/COMET.
- Fabricated-memory and unsolicited-plan checks are phrase-based, then a clarification rewrite. They are not a full NLI verifier.
- Phrase-level safety is not a complete multilingual clinical safety system.

Details of the adapters: `docs/indic_adapters.md`.
Milestone A report: `evaluation/results/m31a_memory_2026-10-21.md`.
Milestone B–F report: `evaluation/results/m31_bf_2026-10-21.md`.
