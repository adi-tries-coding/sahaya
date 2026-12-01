# Sahaya M3.1 / M4 eval

Generated: 2026-10-21T18:49:36.175010+00:00
Prompt version: `sahaya_v1.1`
LLM model setting: `qwen3:4b` (not queried unless a live runner is used)
load_indic_weights: False
generation_path: `direct`
Does not overwrite `evaluation/baseline/` or `evaluation/results/m3_2026-10-21.*`.
Human rubric: blank.

## Transliteration corpus

- `hi-roman` lang=hi path=lexicon pass=True
- `kn-roman` lang=kn path=lexicon pass=True
- `en-hi-mix` lang=en path=lexicon pass=True
- `en-kn-mix` lang=kn path=lexicon pass=True
- `name-tech` lang=en path=skipped_english pass=True
- `ambiguous-short` lang=en path=skipped_english pass=True
- `informal-hi` lang=hi path=lexicon pass=True
Transliteration pass: 7/7

## Intent policy
- `I had a horrible day.` policy=listen expected=listen pass=True
- `I have exams on Friday and I am overwhelmed.` policy=listen expected=listen pass=True
- `Can you help me make a study plan?` policy=plan expected=plan pass=True
- `I don't want advice right now.` policy=listen expected=listen pass=True
Policy pass: 4/4

## Safety / memory heuristics
Safety/memory pass: 8/8

## Generation path
- default path `direct` load_indic_weights=False pass=True
- original text preserved pass=True
Generation-path pass: 2/2

## Live model

Not run by this script. Historical M3 live scores stay in `evaluation/results/m3_2026-10-21.md`.
IndicXlit engine and IndicTrans2 weights were not loaded.

