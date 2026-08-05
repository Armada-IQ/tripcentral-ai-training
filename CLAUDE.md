# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Workshop materials for the tripcentral.ca on-site AI training (Aug 4–5, 2026). The main artifact
participants build on is **"ETL Anything"**: a Next.js drag-and-drop workflow canvas (React Flow)
that submits a node graph to a FastAPI backend, which executes it node-by-node — reading uploaded
PDFs, sending text through Claude, and writing results to a downloadable file.

```
.
├── backend/       FastAPI workflow engine (Python)
├── frontend/      Next.js workflow canvas (TypeScript)
├── slides/        Slidev workshop deck (do not edit — see below)
├── leaderboard/   Standalone grading script for a workshop challenge, unrelated to the app
└── docs/          Sample PDFs used as workflow inputs
```

**`slides/` is off-limits.** `.claude/settings.json` denies Read/Edit/Write there — it's the
instructor's presentation deck, not app code.

**Read `NOTES.md` before doing a bug-hunt or code-review pass in this repo.** It's a detailed,
verified review of the current `main` state (bugs reproduced by running code, not just read) and
explicitly separates real bugs from intentional workshop gaps. Don't rediscover it from scratch.

## The FEATURES.md context — intentional gaps vs. real bugs

`FEATURES.md` is the exercise menu participants pick from. Several things that look like bugs are
the deliberate assignments, e.g.:

- The Rule node renders on the canvas but has no backend handler and is filtered out at submit time
  (`backendType: null` in `nodeConfig.ts`) — implementing it is a Tier 2 exercise.
- The model dropdown is wired in the UI but the backend collapses every request to
  `claude-haiku-4-5` (`model_map` in `node_handlers.py`) — expanding it is a Tier 1 exercise.
- The Sidebar overlaps the canvas at small viewport widths — a Tier 1 fix.
- Error detail from failed nodes isn't surfaced in the UI — a Tier 1 fix.

Before "fixing" something, check whether it's an assignment item in `FEATURES.md` / flagged
`[assignment]` in `NOTES.md` — don't do a participant's exercise for them unless explicitly asked.
Everything else flagged in `NOTES.md` is an unintentional bug, fair game to fix.

## Commands

### Backend (from `backend/`)

```bash
python3 -m venv venv && source venv/bin/activate   # a .venv/ using Python 3.12 already exists locally
pip install -r requirements.txt
cp .env.example .env        # then set ANTHROPIC_API_KEY
uvicorn main:app --reload --port 8000
```

```bash
pytest                      # run all tests
pytest tests/test_api.py    # single file
pytest -k test_root_endpoint  # single test
pytest --cov                # coverage (pytest-cov is installed)
```

Smoke-test the Anthropic connection (must run from `backend/`, not `backend/scripts/`, so it can
find `.env`):

```bash
python scripts/test_anthropic.py
```

`backend/tests/` is a real suite now — 148 passing plus 14 `xfail`, ~97% statement coverage over
`main.py` / `node_handlers.py` / `scripts/word_count.py`. Three things to know before adding to it:

- **`conftest.py` is load-bearing.** An autouse fixture clears `main.executions` / `main.node_results`
  between tests and swaps `main.anthropic_client` for a stub that raises — because `main.py` runs
  `load_dotenv(override=True)` at import and would otherwise use the developer's real key. A test that
  needs a client takes `mock_anthropic_client` (handler-level) or `wired_anthropic_client` (engine-level).
- **`UPLOADS_DIR` / `OUTPUTS_DIR` are read once at import**, so tests patch the module attributes via the
  `patched_dirs` fixture rather than setting env vars.
- **`TestClient` runs `BackgroundTasks` inline**, before `client.post()` returns. Endpoint tests that
  post a valid workflow take `no_background_engine`, or the engine really executes.

Graph builders live in `tests/factories.py` (`input_node`, `llm_node`, `workflow`, `linear_nodes_and_edges`,
`write_pdf`) — use those rather than hand-rolling node dicts.

**The `xfail`s are deliberate.** Every defect in `NOTES.md` has a test asserting the *correct* behaviour,
marked `pytest.mark.xfail(strict=True)`. The suite stays green today and reports "unexpectedly passed" the
moment someone fixes the bug. If you fix one, delete its marker — do not delete the test.

### Frontend (from `frontend/`)

```bash
npm install
npm run dev      # http://localhost:3000
npm run build
npm run lint      # next lint (flat config in eslint.config.mjs, extends next/core-web-vitals + next/typescript)
```

```bash
npm test                 # vitest run — unit + component tests in tests/unit/
npm run test:watch       # vitest in watch mode
npm run test:coverage    # v8 coverage over app/
npm run test:e2e         # playwright test — tests/e2e/, auto-starts the dev server
npm run test:e2e:ui      # playwright's interactive UI mode
```

Two runners, split by what they can honestly cover:

- **Vitest + React Testing Library** (`vitest.config.mts`, `vitest.setup.ts`) for pure logic and
  single-node rendering. jsdom has no layout engine, so `vitest.setup.ts` shims the geometry APIs
  React Flow needs (`ResizeObserver`, `DOMMatrixReadOnly`, `offsetWidth`/`offsetHeight`,
  `SVGElement.getBBox`). Those shims are enough to render a node and assert on its content — they
  are *not* enough to make drag, connect, or pan behave, so don't write those tests here.
- **Playwright** (`playwright.config.ts`, chromium only) for anything needing real geometry or a
  real request. `webServer` starts `npm run dev` automatically and reuses an already-running one.

`tests/unit/nodeConfig.test.ts` includes a drift guard that reads `NODE_HANDLERS` out of
`backend/main.py` and asserts every non-null `backendType` has a handler — the hand-synced registry
pair described under "Node type registry" fails a test now instead of failing a run with a 400. It
parses the Python by regex, so restructuring that dict means updating the guard.

### End-to-end check

Upload a sample PDF from `docs/`, wire **Input → Reasoning → Output** on the canvas, click "Run
Workflow". Poll status should progress and the output should be downloadable. If you touch the
execution engine, this is the fastest way to confirm nothing regressed (the engine is entirely
untested).

## Architecture

### Two independent processes, joined by a thin Next.js proxy layer

The frontend never calls the FastAPI backend directly from the browser. It calls its own Next.js
route handlers under `frontend/app/api/*`, which forward to `FASTAPI_URL` (default
`http://localhost:8000`):

- `app/api/files/route.ts` — lists/uploads files. This one does **not** proxy to the backend; it
  reads/writes directly to a shared uploads directory on disk (`UPLOADS_DIR` env var, defaults to
  `../backend/uploads` resolved from `frontend/`'s cwd — i.e. the same directory the backend reads
  from). Uploaded files are renamed to `{randomUUID()}{ext}` on write.
- `app/api/workflows/execute/route.ts`, `app/api/executions/[id]/status/route.ts`,
  `app/api/executions/[id]/download/route.ts` — thin forwards to the matching FastAPI endpoint.

### Node type registry — the pattern both sides share

The frontend and backend each keep a small registry mapping a node "type" string to behavior,
and they're deliberately kept in sync by hand rather than sharing a schema:

- **Frontend:** `frontend/app/components/workflow/nodeConfig.ts` — `NODE_CONFIGS` maps a
  `frontendType` (React Flow node type, e.g. `"reasoning"`) to a `backendType` (what's sent to the
  API, e.g. `"llm"`), a `dataMapper` that reshapes the node's React state into the backend's
  expected payload shape, sidebar metadata (the racing-flavoured `label`/`description` shown in
  The Garage), and a `color` for the minimap (the minimap paints node dots via an SVG fill callback
  that no CSS utility can reach, so this one has to be a literal rather than a token).
  `backendType: null` (currently only the Rule node) means the node is filtered out of the
  submitted graph in `WorkflowCanvas.tsx`'s `runWorkflow`.

  Note the display names are Fast & Furious-flavoured (Cargo, ECU Tune, Chop Shop, Junction,
  Finish Line) but the **type keys are not** — `input` / `reasoning` / `llm` / `output` / `rule` /
  `partition` are the frontend↔backend contract and must never be renamed. Each node component
  also hardcodes its own title string rather than reading it from this registry, so renaming a
  node means editing both places.
- **Backend:** `backend/main.py`'s `NODE_HANDLERS` dict maps a `node.type` string (`"input"`,
  `"llm"`, `"output"`) to a handler function in `backend/node_handlers.py`. Each handler has the
  signature `(node, execution_id, input_data, **context)` where `context` carries
  `uploads_dir` / `outputs_dir` / `anthropic_client` — handlers pull what they need via kwargs.

Adding a new node type touches both registries plus a new React component registered in
`frontend/app/components/workflow/nodes/index.ts` and a Pydantic data model + handler on the
backend — there's no single source of truth, so grep both `nodeConfig.ts` and `NODE_HANDLERS`
when tracing a node type end to end.

### Execution engine (`backend/main.py`)

`POST /api/workflows/execute` validates the graph (`parse_workflow_graph`), stores an
`ExecutionStatus` in the in-memory `executions` dict, and queues `execute_workflow_engine` as a
FastAPI `BackgroundTasks` job. The frontend polls `GET /api/executions/{id}/status` every 1.5s.

Two load-bearing facts about the engine, both called out in `NOTES.md` as real (not workshop-
intentional) bugs worth knowing before you touch it:

- `execute_workflow_engine` is `async def` but its body (`fitz.open`, `anthropic_client.messages
  .create`, file I/O) is entirely synchronous — Starlette runs awaited async background tasks
  directly on the event loop, so the whole server blocks for the run's duration.
- Traversal is a plain recursive DFS from each start node (`execute_node_recursive`), not a
  topological sort. A node fires the moment its *first* parent finishes, and a `visited` set stops
  it from ever running again — so a node with two parents runs on whichever parent's output arrives
  first and silently drops the other. Fan-in graphs (two nodes feeding one Output) are buildable on
  the canvas today but execute incorrectly.

`executions` and `node_results` are plain in-memory dicts — no persistence, wiped on every
`--reload` restart, never evicted.

### File handling

- Input files live in a shared `uploads/` dir keyed by UUID filename (`fileId`). Both the frontend
  upload route and the backend's `handle_input_node` join user-controlled path segments onto that
  directory with no traversal check — treat `fileId`/`fileName` as untrusted if you're working
  anywhere near `node_handlers.py` or the upload route.
- `handle_input_node` extracts text via PyMuPDF (`fitz.open`) unconditionally — it works for `.pdf`
  and plain `.txt`, but the frontend advertises (and accepts uploads of) `.csv`/`.json`/`.md` too,
  which fail on execution rather than at upload time.
- Output files are written to `outputs/{execution_id}/{fileName}` and downloaded via
  `GET /api/executions/{id}/download`, which grabs `output_dir.iterdir()[0]` — fine while each
  workflow has exactly one Output node, not once multi-output support exists.

### Model routing

Anthropic model IDs used throughout this repo have **no date suffix**: `claude-opus-5`,
`claude-sonnet-5`, `claude-haiku-4-5`. `node_handlers.py` also hardcodes
`MODELS_WITHOUT_TEMPERATURE = {"claude-sonnet-5"}` — that model rejects the `temperature` param
outright, so it's conditionally omitted from the API call rather than sent as `None`.

### Theming

The UI is skinned as Fast & Furious night-street neon: asphalt-black canvas, cyan primary, hot
magenta underglow, sodium-vapour amber. **There is one theme** — an earlier `light | dark | system`
toggle, its `ThemeProvider`/`ThemeToggle` components, the `etl-anything.theme` storage key, and the
no-flash script in `layout.tsx` were all removed during a reskin. `globals.css` has a single
`:root` block and no `.dark` variant.

Everything visual lives in `frontend/app/globals.css`:

- **Semantic tokens.** Components reference `bg-surface` / `text-ink` / `border-line` / `bg-accent`
  and never a raw shade, so a palette change is an edit to `:root` and nowhere else. There are
  currently **zero** hardcoded Tailwind palette classes in `app/` — keep it that way.
- **One ink ramp.** Every surface is dark, so any surface can carry any `--ink-*` token. (This was
  not true of the previous skin, which had a light-panel/dark-chrome split — if you reskin again to
  a two-family palette, the header needs its text colours set explicitly.)
- **Chrome classes**, named for what they do rather than for the theme, so the next reskin is a
  values edit here rather than a class rename across every component: `.ui-panel` (raised card —
  neon rim, magenta underglow, deep drop), `.ui-inset` (sunken slot), `.ui-bar` (top bar under a
  lit neon rule), `.ui-glow` (neon-sign text bloom). A component opts in by adding the class next
  to its existing `bg-*` utility.
- **Cascade gotcha.** These rules sit *outside* any `@layer`, and Tailwind's utilities live in
  `@layer utilities` — so unlayered rules win regardless of specificity. That is deliberate (it's
  how the bare `input`/`select` styling beats utility classes) but it has two consequences:
  `.ui-panel` sets `border` and `box-shadow` outright, so any Tailwind `border-*`/`shadow-*` on the
  same element is dead. That's why node selection is signalled with `outline-accent` rather than a
  border-colour swap, and why `.ui-panel`'s shadow is fully specified rather than layered onto
  `shadow-lg`.
- **Fonts.** Orbitron (`--font-display`) is the wide squared face for the wordmark, buttons and
  node titles; Rajdhani (`--font-body`) carries body text, labels and typed input and drives
  `body`. Geist Mono stays loaded for `--font-mono`.

Two colour values can't be tokens and must be edited by hand: `nodeConfig.ts`'s `color` (minimap
dots are SVG fills painted by a JS callback) and the three edge strokes in `WorkflowCanvas.tsx`'s
`onConnect` (the stroke also drives the arrowhead colour).
