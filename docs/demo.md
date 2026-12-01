# Teacher demo (this laptop)

Sahaya runs only on this PC. Open **http://localhost:3001** (port 3000 is already used by another app).

## Start

From the project folder, in PowerShell:

```powershell
powershell -File scripts/start-demo.ps1
```

Or three windows: `ollama serve`, `python -m backend.main`, `npm run dev:3001` in `frontend`.

Create an account, then stay on this laptop’s browser. Sign-in lasts eight hours. If chat sends you back to Sign in, sign in again — that message is not Sahaya talking.

## What to show

1. **Chat** — English, then romanized Hindi if you want. First reply can take about a minute while Qwen loads.
2. **Crisis path** — a clearly suicidal line should return the YAML reply with **Tele-MANAS 14416**, not a free-form model essay.
3. **Voice** — press Voice, speak, press Voice again. **Stop** interrupts playback. Allow the microphone when the browser asks.
4. **Journal / mood / practices** — they stay on this machine. Ordinary chat does **not** search the journal.
5. **Paper numbers** — `docs/paper.md`. Live chat vs Echo was 13/18 vs 1/18. Indic A/B/C heuristics each 12/13. Human scores are blank.

## What not to claim

- Not a doctor, therapist, or diagnostic device
- Not realtime voice; no ASR WER or TTS MOS
- Hindi/Kannada fluency is not claimed
- Automatic Indic checks tied at 12/13; lexicon transliteration is not an MT quality win
- Official IndicXlit pip/fairseq still fails on Python 3.13; the demo loads local IndicXlit v1.0 CTranslate2 weights. Measured RAG used hash embeddings, not BGE-M3
- Human rubric is blank; later empty-Ollama repair is not back-dated into M3
- WHO / data.gov.in ingestion is optional; normal chat does not need it
- Several API workers, a job queue, and a hosted vector database are not implemented

If chat says “Yeah? What happened?”, Ollama is down. Start `ollama serve`, then restart the API.
