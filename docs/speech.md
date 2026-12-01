# Speech (M7–M9)

Sahaya chat is still text-first. Speech runs on this laptop only. This is **not realtime**.

## Pipeline

1. **Voice** (push-to-talk): press to record, press again to stop.
2. Clip → `POST /api/speech/transcribe` (local Whisper tiny).
3. Transcript → the same chat path as typing.
4. If the reply is not a crisis template, the courtyard plays it through `POST /api/speech/speak`.
5. **Stop** interrupts playback (and cancels an in-flight speak request). Crisis replies are never autoplayed; **Listen** remains click-to-play.

Typed chat does not depend on the microphone or TTS.

## Engines

- STT: `faster-whisper` tiny, CPU, `local_files_only=True`. Path: `backend/data/asr/whisper-tiny`.
- TTS (Listen): local VoiceStudio OmniVoice when the app is open on port 3900. Sahaya sends the reply language (`en`, `hi`, `kn`, `ta`, `te`, `ml`, …) so the clip matches the text. The courtyard **Speaking voice** dropdown lists cloned VoiceStudio profiles and designed voices (Helpdesk, Calm Guide, and other featured presets). This is not realtime.
- Fallback if VoiceStudio is closed or a render times out: Piper neural voices (English, Hindi, Tamil, Telugu, Malayalam), Meta MMS-TTS for Kannada, then `espeak-ng`, then Windows SAPI for English.
- Weights live under `backend/data/tts/` and are never fetched at chat runtime (`python scripts/download_tts.py`). No MOS table.

## Flags

| Variable | Demo laptop | Meaning |
| --- | --- | --- |
| `LOAD_ASR_WEIGHTS` | `true` | Must be true **and** `ASR_MODEL_PATH` must already exist. |
| `ASR_MODEL_PATH` | `backend/data/asr/whisper-tiny` | Local model directory. |
| `LOAD_TTS` | `true` | Off in pytest. Windows SAPI, and the English fallback when VoiceStudio is closed. |
| `VOICESTUDIO_ENABLED` | `true` | Listen uses the local VoiceStudio OmniVoice app for every reply language. Off in pytest. |
| `VOICESTUDIO_VOICE` | `demo0001` | Bundled VoiceStudio clone profile. |
| `VOICESTUDIO_MODEL` | `omnivoice` | Active VoiceStudio engine. |
| `VOICESTUDIO_TIMEOUT_SECONDS` | `120` | OmniVoice on a 4 GB laptop GPU can take tens of seconds. Piper runs if this budget is hit. |

Runtime never fetches weights. Tests keep speech flags false.
