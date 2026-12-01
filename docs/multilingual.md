# Multilingual pipeline

English-hub design:

1. Script detection (Unicode blocks)
2. IndicLID: language + romanized flag
3. IndicXlit if romanized
4. IndicTrans2 to English if not English
5. Downstream safety + RAG + LLM in English
6. IndicTrans2 back to user language
7. Optional romanized output if the user typed romanized

Code-mixing (e.g. Kannada + English in Latin script) must not crash the pipeline: low LID confidence triggers mixed-token transliteration then translation.

Quality gate languages: `en`, `hi`, `kn`. Others are configured in `config/languages.yaml` with `quality_gate: wired`.
