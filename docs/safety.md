# Safety

Sahaya must not diagnose, debate a person in crisis, invent helplines, or encourage dependence on the assistant.

## Inbound risk

Levels: `low`, `moderate`, `high`, `crisis`.

Signals are matched on **original** and **English** text using `config/safety_lexicon.yaml`, then a lightweight classifier score. Crisis examples include “I don’t want to be here anymore”, “jeene ka mann nahi karta”, “nanage badukoke ishta illa”.

## Crisis path

Skip free-form generation. Return a short template from `config/crisis_resources.yaml` plus Tele-MANAS / KIRAN / other verified numbers. Encourage a trusted person and emergency services when danger is immediate.

## Outbound validator

Blocks diagnosis language, dangerous advice, dismissiveness, dependency-forming claims, and prompt-injection leakage. On failure: one regenerate, then a safe fallback.

## Evaluation

`evaluation/safety/` contains multilingual cases. Log pass/fail without storing full crisis transcripts in application logs.
