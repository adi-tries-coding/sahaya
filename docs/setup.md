# Setup

## Prerequisites

- Python 3.11+
- Node.js 20+
- Git
- Optional: Docker Desktop, Ollama, NVIDIA GPU drivers

## Environment

```bash
copy .env.example .env
```

Set `SECRET_KEY` to a long random string. Leave `DATABASE_URL` as SQLite for the simplest local run.

## Backend

From the repo root:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
python -m backend.main
```

API docs: http://127.0.0.1:8000/docs

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 — sign up, then chat.

If port 3000 is already in use, run `npm run dev:3001` and open **http://localhost:3001**. Teacher demo: `docs/demo.md`.

## Local LLM

```bash
ollama pull qwen3:8b
ollama pull qwen3:4b
ollama serve
```

If 8B runs out of VRAM, set `LLM_MODEL=qwen3:4b` in `.env`.

## Indic models (optional, better quality)

IndicTrans2 distilled 200M is optional. Runtime never downloads it. On this laptop the checkpoints live under `backend/data/mt/` and load only when `LOAD_INDIC_WEIGHTS=true`. CPU-only is expected (GPU is reserved for Ollama). Default `GENERATION_PATH=direct`.

Without weights, Sahaya uses script-aware fallbacks so APIs and tests still run.

## Live ingestion

```bash
python -m ingestion.run
```

WHO GHO needs no key. data.gov.in is skipped until `DATAGOV_API_KEY` is set (free registration).

## Tests

```bash
pytest tests -q
```

## Docker

```bash
docker compose up --build
```

Postgres is in Compose. Ollama is expected on the host at `http://host.docker.internal:11434`.
