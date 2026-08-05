# Code Review Notes

Findings from a read-through of `backend/` and `frontend/` on 2026-08-04 (branch `main`, commit `96e9179`).

**Read this first:** this is a workshop repo, and several "bugs" are deliberately the exercises in
[FEATURES.md](FEATURES.md) — the Rule node, the model dropdown, the missing toast, the sidebar
overlap. Those are marked **[assignment]** below so nobody accidentally does a participant's work
for them. Everything else is unintentional.

Findings marked **[verified]** were reproduced by running code, not just read.

---

## Critical

### 1. `POST /api/workflows/execute` blocks until the whole workflow finishes **[verified]**

`backend/main.py:347` — `execute_workflow_engine` is declared `async def` but its body is entirely
synchronous (`fitz.open`, `anthropic_client.messages.create`, file writes). Starlette awaits async
background tasks directly on the event loop, so the loop is blocked for the full duration of the run.

Measured with a minimal repro mirroring the current shape (3-second stand-in for the LLM call):

```
async  engine -> POST returned 'queued' after 3.01s
sync   engine -> POST returned 'queued' after 0.02s
```

Consequences:

- The endpoint advertises `status: "queued"` and an `execution_id` for polling (`main.py:495`), but
  it doesn't return until the work is already done. The frontend `await`s that fetch
  (`WorkflowCanvas.tsx:254`), so the UI sits on "Submitting workflow..." for the entire run and only
  starts polling after everything has completed. **The progress bar and per-node status are
  effectively dead code** — they render one final 100% frame.
- The whole server is stalled meanwhile. In the workshop everyone shares one backend per machine, but
  any concurrent request — another user's poll, the health check — waits behind the LLM call.

Fix: change `async def execute_workflow_engine` to `def`. Starlette then runs it in a threadpool.
Nothing inside it is awaited, so the body needs no other change.

### 2. Branching workflows silently drop results **[verified]**

`backend/main.py:241-293`. A node executes as soon as its *first* parent finishes, and `visited`
(`main.py:260-264`) prevents it from ever running again. There is no topological ordering and no
wait-for-all-parents. Separately, the input lookup at `main.py:280-284` takes the first source that
happens to have a result and `break`s, so a node with two parents silently uses one and discards the
other.

Ran a diamond (`Input → {LLM B, LLM C} → Output`) through the real engine with a stubbed
`execute_node`:

```
execution order   : A -> B -> D -> C
D's input         : output-of-B
C ran before D?   : False
C's output used?  : False
```

The Output node ran before one of its inputs existed, wrote a file from partial data, and the run was
reported **completed** with no warning. This graph is buildable on the canvas today — drag two
Reasoning nodes off one Input and wire both into one Output.

Fix: compute in-degree per node, only execute when every incoming edge has produced a result, and
collect *all* parent outputs rather than the first.

### 3. Path traversal — arbitrary file read and arbitrary file write **[verified]**

Node `data` is deserialized straight from the request body and used as a filesystem path with no
sanitization.

- **Read:** `backend/node_handlers.py:37` — `uploads_dir / data.fileId`.
- **Write:** `backend/node_handlers.py:185` — `output_dir / data.fileName`.

`pathlib` semantics make both trivially escapable, including with an absolute path, which discards
the base directory entirely:

```
uploads / "../../../../etc/hosts"  ->  /Users/.../backend/uploads/../../../../etc/hosts
uploads / "/etc/hosts"             ->  /etc/hosts
outputs/exec123 / "/tmp/pwned.sh"  ->  /tmp/pwned.sh
```

The read side is an exfiltration primitive: the file's text is sent to Claude and written to an output
file that `GET /api/executions/{id}/download` will hand back. It's limited to formats PyMuPDF can
parse, but that includes `.pdf` and `.txt`. The write side is worse — a workflow can drop a file
anywhere the server user can write, under any name.

The frontend upload route is not the problem (it generates its own UUID name at
`app/api/files/route.ts:76`); the backend just never validates that `fileId` came from there.

Fix: resolve both paths and assert they stay within their base directory, e.g.
`p = (base / name).resolve(); if not p.is_relative_to(base.resolve()): raise ValueError(...)`.
Rejecting any `fileName` containing a separator would also do for the output side.

---

## High

### 4. Truncated LLM output is written to disk as if complete

`backend/node_handlers.py:128-146`. `max_tokens` is hardcoded to 4096 and `message.stop_reason` is
never inspected. When Claude hits the cap, the API returns `stop_reason: "max_tokens"` with a partial
response — the handler passes that partial text downstream, the Output node writes it, and the run is
marked **completed**. On the sample contract PDFs in `backend/docs/`, "extract every clause as JSON"
is well within range of exceeding 4096 output tokens.

Fix: check `stop_reason` and fail the node with a useful error (or raise `max_tokens` and stream —
see `shared/claude-api` guidance: non-streaming requests above ~16K risk SDK HTTP timeouts, so
streaming is the right move if the cap goes up much).

Related, same call site: `message.usage` is discarded, so there's no token or cost accounting
anywhere in the app.

### 5. A non-text first content block yields a silent empty file

`backend/node_handlers.py:143-146`:

```python
response_text = ""
if message.content and len(message.content) > 0:
    if message.content[0].type == "text":
        response_text = message.content[0].text
```

If block 0 is ever not `text`, `response_text` stays `""`, no error is raised, and the Output node
writes an empty file on a "successful" run. Iterate all blocks and select the text ones rather than
indexing block 0.

### 6. Uploading `.csv`, `.json`, or `.md` fails mid-run **[verified]**

The UI advertises five formats (`InputNode.tsx:170`) and the upload route accepts all five
(`app/api/files/route.ts:57`), but `handle_input_node` calls `fitz.open()` unconditionally
(`node_handlers.py:47`). Tested each extension against the installed PyMuPDF:

```
a.txt    -> opened ok, 1 page(s), text='hello world\n'
b.csv    -> FileDataError: Failed to open file ...
c.json   -> FileDataError: Failed to open file ...
d.md     -> FileDataError: Failed to open file ...
```

So three of the five advertised types upload cleanly and then blow up after the user has built and
started a workflow. Either branch on extension in the input handler (plain read for text formats) or
narrow the accepted types on both frontend paths.

### 7. Empty upstream output is misreported as "no input"

`backend/node_handlers.py:99` and `:176` both guard with `if not input_data:`. An upstream node that
legitimately returns `""` or `{}` — an empty extraction, a "no matches" result — trips the
`requires input from previous node` error path. Use `if input_data is None:`.

### 8. Model selection is silently ignored **[assignment]**

`backend/node_handlers.py:119-122` — a one-entry `model_map` collapses every request to
`claude-haiku-4-5`. This is the "Expand model support" Tier 1 item, but note the logging at
`node_handlers.py:123` prints both the requested and the used model, so it at least isn't invisible in
the server log. When implementing: the current model IDs are `claude-opus-5`, `claude-sonnet-5`, and
`claude-haiku-4-5` — no date suffixes.

### 9. Rule nodes produce a guaranteed 400 **[assignment]**

`WorkflowCanvas.tsx:219-222` drops nodes whose `backendType` is `null`, but `:232-236` maps **all**
edges unconditionally. Any canvas containing a wired Rule node therefore sends edges pointing at a
node that isn't in the payload, and `parse_workflow_graph` rejects it at `main.py:167-173`. The Tier 2
item is to implement the backend handler; until then the frontend should at least filter edges whose
source or target was dropped, so the failure is a clear UI message instead of a backend 400.

---

## Medium

### 10. `type` and `data` on a node can disagree

`backend/main.py:71-75` — `data` is a bare `Union[InputNodeData, LLMNodeData, OutputNodeData]` with no
discriminator tied to `type`. Pydantic picks whichever member fits the payload shape, independent of
what `type` says. Only input nodes get a consistency check (`main.py:188-196`); an `llm` node carrying
output-shaped data validates fine and then dies on `data.prompt` mid-execution. Use
`Field(discriminator=...)` or validate `type`↔`data` for all three.

### 11. Download picks an arbitrary file

`backend/main.py:552-557` — `output_files[0]` from `output_dir.iterdir()`, whose order is not
guaranteed. Fine for the current single-output design, but the Tier 2 "Bulk PDF import" and
"Additional export formats" items will break it. It also doesn't check that the entry is a file, so a
directory in there would fail inside `FileResponse` rather than with a clean error.

### 12. `Content-Disposition` is built by string interpolation

`backend/main.py:579` — `f'attachment; filename="{output_file.name}"'` where the name is
user-controlled via the Output node. A quote in the filename breaks the header; combined with finding
#3 this is a header-injection surface. Let Starlette handle it — `FileResponse(filename=...)` already
sets the header correctly (`main.py:577`), so the manual `headers=` override is both redundant and the
risky path.

### 13. No auth, rate limiting, or request size limits

No endpoint on either service authenticates. Anyone who can reach `:8000` can execute workflows
against the shared `ANTHROPIC_API_KEY`, and `/api/files` on `:3000` accepts uploads with no size cap —
`route.ts:80-82` buffers the entire file into memory via `arrayBuffer()`. CORS is hardcoded to
localhost (`main.py:38-44`), which is the only thing limiting browser-based access.

### 14. `/api/files` exposes every user's uploads

`app/api/files/route.ts:25-34` lists the whole shared uploads directory to any caller, and any listed
name can be used as an input node's `fileId`. On a shared workshop backend that means participants see
and can process each other's documents. Acceptable for the session; not a pattern to carry forward.

### 15. Unbounded in-memory state

`backend/main.py:50-51` — `executions` and `node_results` are plain dicts that are never evicted. They
also don't survive `--reload`, which fires on every backend file save; the frontend's poll then 404s
and surfaces as a generic failure. `uploads/` and `outputs/` have no cleanup either, and both already
hold weeks of stale workshop data.

### 16. Directory creation without `parents=True`

`backend/main.py:126-127` and `node_handlers.py:182`. If `UPLOADS_DIR`/`OUTPUTS_DIR` is set to a
nested path that doesn't exist yet, this raises `FileNotFoundError` at import.

### 17. Redundant validation

`parse_workflow_graph` runs once in the endpoint (`main.py:457`) and again in the engine
(`main.py:368`), duplicating ~50 lines of log output per run.

### 18. Progress never reaches 100% on partial failure

`main.py:307` increments `completed_nodes` only on success, while `total_nodes` counts every node
including ones later marked `skipped` (`main.py:341`). A failed run leaves the bar stuck at a fraction
with no indication that the remainder will never run.

### 19. `datetime.utcnow()` is deprecated

`main.py:273, 299, 333, 405, 419, 480`. Deprecated since Python 3.12 (the repo targets 3.12+, and the
local venv is 3.13), and it produces naive timestamps that the ISO strings don't mark as UTC. Use
`datetime.now(timezone.utc)`.

---

## Low

### 20. Node data is mutated directly instead of through React Flow state

`InputNode.tsx:53-56` and `:83-87` assign to `data.fileId` / `data.fileName` in place. It works today
only because `dataMapper` later reads the same object by reference, and it's why the component needs
the shadow `selectedFile` state to re-render at all. Use `useReactFlow().setNodes` (or
`updateNodeData`). The two paths also disagree on semantics: upload sets `fileName` to the *original*
filename while select sets it to the on-disk UUID name, so the dropdown's selected label doesn't match
what was picked.

### 21. Node IDs can collide

`WorkflowCanvas.tsx:112` — `` `${type}_${+new Date()}` `` is millisecond-resolution. Two nodes created
in the same millisecond share an ID, which React Flow and the backend's `node_lookup` both treat as
one node. `crypto.randomUUID()` is already used elsewhere in the app.

### 22. "Save" is a no-op

`WorkflowCanvas.tsx:378-381` — button with no `onClick`. Covered by the Tier 2 "Workflow
import/export" item, but as shipped it looks functional and silently does nothing.

### 23. Drive / S3 source types are UI-only

`InputNode.tsx:221-230` collects a Path/URL into local state that `nodeConfig.ts:59-62` never reads.
Selecting either source type produces a node that submits an empty `fileId`.

### 24. Download errors are masked

`WorkflowCanvas.tsx:308` calls `response.json()` on a failed download response. The download proxy can
return a non-JSON body, in which case the parse throws and the user sees the parse error instead of
the actual failure.

### 25. Error detail is swallowed **[assignment]**

`main.py:332` stores `str(e)` per node and `main.py:418` stores the run-level error, but the UI renders
a single inline line (`WorkflowCanvas.tsx:176`) and never surfaces `execution.nodes[*].error`. This is
the Tier 1 "Error detail surfacing" item.

### 26. Dead code

`node_handlers.py:213-239` — `handle_langgraph_node` raises `NotImplementedError`, is imported at
`main.py:24`, and is not in the `NODE_HANDLERS` registry, so it is unreachable.

### 27. Dependencies are entirely unpinned

`backend/requirements.txt` lists ten packages with no version constraints. A fresh install picks up
whatever is current — including a major-version `anthropic` bump. The venv currently has
`anthropic==0.97.0`.

### 28. No real test coverage — **resolved 2026-08-05**

Was: 39 `pass`-bodied stubs across `backend/tests/` plus stub fixtures, and no test setup under
`frontend/`.

Now: 148 backend tests (pytest, ~97% statements over `main.py` / `node_handlers.py` /
`scripts/word_count.py`), 140 frontend tests (vitest — all four route handlers at 100% statements),
and 14 Playwright specs. `bash scripts/coverage.sh` regenerates `coverage-report.html` with both
stacks merged.

Every finding above that is still open has a test asserting the **correct** behaviour, marked
`xfail(strict=True)` / `it.fails` — so the suite is green today and will report "unexpectedly
passed" the moment the bug is fixed. When you fix one, delete the marker, not the test:

| Finding | Spec |
|---|---|
| #2 fan-in drops parents | `backend/tests/test_engine.py` (2) |
| #3 path traversal, read + write | `backend/tests/test_security.py` (4) |
| #4 truncated LLM output | `backend/tests/test_node_handlers.py` (1) |
| #5 non-text first content block | `backend/tests/test_node_handlers.py` (1) |
| #7 empty output vs. no input | `backend/tests/test_node_handlers.py` (3) |
| #9 edges to dropped Rule nodes *[assignment]* | `frontend/tests/unit/workflowPayload.test.ts` (1) |
| #18 progress never reaches total | `backend/tests/test_engine.py` (1) |
| #21 colliding node ids | `backend/tests/test_workflow.py` (1) |
| #30 (below) | `backend/tests/test_workflow.py` (1) |

Findings #1 (blocking engine) and #10 (`type`/`data` mismatch) were already fixed in the code before
this pass and now have passing regression tests instead.

### 30. A node failure hides which node actually failed **[verified]**

`main.py:354-368` recurses into downstream nodes *inside* the parent's own `try`, so a child's
exception unwinds through every ancestor's `except`. Each ancestor then overwrites its own
`completed` status with `failed` and re-marks its children `skipped`. Running `Input → LLM → Output`
with the LLM node raising gives:

```
input_1    status=failed     error='llm_1 blew up'   <- actually succeeded
llm_1      status=skipped    error='llm_1 blew up'   <- actually the failure
output_1   status=skipped    error=None
```

So the one node that really failed is the only one *not* marked `failed`, and a node that completed
is blamed for an error it never raised. Combined with #25 (the UI never renders per-node errors),
there is no way to tell from the app which node broke.

Fix: recurse outside the `try`, or catch per-child and record the failure against the child only.

### 29. Repo hygiene

`CLAUDE.md` is empty (0 bytes). `codebase-map.html` and `transcript/` are untracked.
`slides/pages/day-{1,2}/*.md` have uncommitted edits.

---

## Suggested order

1. **#1** — one-word fix (`async def` → `def`), and it's what makes the progress UI work at all.
2. **#3** — path traversal, both directions; small and self-contained.
3. **#4 / #5 / #7** — the silent-wrong-output cluster in `handle_llm_node`.
4. **#2** — real design work; the engine needs proper topological execution before Rule/branching
   nodes (Tier 2) can land.
