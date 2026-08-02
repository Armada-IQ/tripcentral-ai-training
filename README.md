# Tripcentral.ca AI Training

Workshop materials for the tripcentral.ca on-site (August 4–5, 2026). Builds an "ETL Anything" workflow tool: a Next.js canvas UI that drives a FastAPI workflow engine calling Claude through the Anthropic API.

## Repo layout

```
.
├── backend/    FastAPI workflow engine (Python)
├── frontend/   Next.js workflow canvas (TypeScript)
└── slides/     Slidev workshop deck (TypeScript/Vue)
```

## Prerequisites

- **Python** 3.12+
- **Node.js** 22.12+
- An **Anthropic API key** — the instructor will hand these out; you do not need to create your own account
- **Claude Code** and **Claude Desktop** installed

## Setup

```bash
git clone https://github.com/Armada-IQ/tripcentral-ai-training.git
cd tripcentral-ai-training
```

### Backend (terminal 1)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env and set ANTHROPIC_API_KEY to the key you were given
uvicorn main:app --reload --port 8000
```

> **Note:** `.env` overrides your shell exports. If you copy the example, fill in `ANTHROPIC_API_KEY` — an empty value will mask your shell value. To rely on shell exports alone, skip the `cp` step.

Verify the server is up:

```bash
curl http://localhost:8000/
# {"service":"ETL Anything API","status":"running","version":"1.0.0"}
```

Smoke-test the Anthropic connection. Run this from the `backend/` directory (not from inside `scripts/`) so the script can find `.env`:

```bash
python scripts/test_anthropic.py
# should print a ping reply and token usage
```

### Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

The frontend uses sensible defaults (`http://localhost:8000` for the backend, `../backend/uploads` for the uploads directory). Copy `.env.local.example` to `.env.local` only if you need to override them.

### Slides (optional, terminal 3)

The workshop deck runs as a [Slidev](https://sli.dev) app. The instructor will be presenting these — participants can also run them locally to follow along or revisit later.

```bash
cd slides
npm install
npm run dev
```

Open http://localhost:3030.

### End-to-end check

In the UI, upload one of the sample PDFs from `backend/docs/`, build a simple **Input → LLM → Output** workflow, and run it. The output file should be downloadable from the UI.

## Workshop branches

- `main` — starting state

## Help

Ask the instructor during the session.
