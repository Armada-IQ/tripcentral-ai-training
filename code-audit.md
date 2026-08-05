# Code Audit — `/code-review medium`

Findings from a background code review of the current diff (Partition node feature),
ranked most severe first.

## 1. Partition node import will fail on a fresh clone

**File:** `backend/node_handlers.py:13`

`handle_partition_node` imports `scripts.word_count`, but `backend/scripts/word_count.py` is
untracked and excluded by `backend/.gitignore` (`backend/scripts/*`, only `test_anthropic.py` is
exempted).

**Failure scenario:** A fresh `git clone` of the repo (a workshop participant, CI, or another
machine) starts the backend and runs any workflow with a Partition node — `from scripts.word_count
import measure_sections` raises `ModuleNotFoundError`, and the Partition feature this whole diff
adds is unusable outside the author's local checkout.

## 2. Temperature slider renders for a model that ignores it

**File:** `frontend/app/components/workflow/nodes/ReasoningNode.tsx:108`

The temperature slider always renders regardless of selected model, but the backend now silently
drops `temperature` for `claude-sonnet-5` (`MODELS_WITHOUT_TEMPERATURE` in
`node_handlers.py:20`), and this diff is what added `claude-sonnet-5` as a selectable Reasoning-node
model.

**Failure scenario:** User selects Claude Sonnet 5 in the ECU Tune node, drags the temperature
slider to 0.9, sees `Temperature: 0.90` reflected in the UI, and runs the workflow — the value is
silently ignored server-side. The sibling `PartitionNode.tsx` added in the same diff correctly
gates its slider with a `supportsTemperature` check; `ReasoningNode` has no equivalent, so the same
PR ships the fix in one node and not its sibling.

## 3. `MODELS_WITHOUT_TEMPERATURE` duplicated with no drift guard

**File:** `backend/node_handlers.py:20` (duplicated in `frontend/app/components/workflow/nodes/PartitionNode.tsx:16`)

`MODELS_WITHOUT_TEMPERATURE` is duplicated verbatim as a hand-typed JS `Set` in `PartitionNode.tsx`,
kept in sync only by a code comment, with no drift-guard test (unlike the `NODE_HANDLERS`/
`nodeConfig.ts` pairing, which `nodeConfig.test.ts` enforces by parsing `main.py`).

**Failure scenario:** A future model is added to or removed from the backend set without updating
the frontend `Set` (or vice versa) — the UI shows/hides the temperature slider inconsistently with
what the backend actually does with the parameter, and nothing in CI catches it.

## 4. Partition summarization batches run sequentially

**File:** `backend/node_handlers.py:438`

`_summarize_sections` issues one blocking, streamed Anthropic tool-use call per character-budget
batch sequentially in a loop, even though each batch's summary is independent of the others.

**Failure scenario:** A large document that splits into 5 summary batches at roughly 5-10s per
streamed call takes 25-50s serially inside the synchronous Partition handler; running independent
batches concurrently (e.g. a thread pool, since the engine already runs handlers in a worker
thread) would cut that to roughly the slowest single call, shortening how long every user's
workflow-status poll reports "processing."

## 5. Node type validator silently falls back on unmapped types

**File:** `backend/main.py:113`

The new `Node._match_data_to_type` validator silently falls back to Pydantic's shape-based Union
resolution (`return values`) when a node's type isn't found in `NODE_DATA_MODELS` — exactly the
type/data-mismatch bug (NOTES.md #10) this validator exists to close.

**Failure scenario:** The next node type is added to `Literal["input","llm","output","partition",...]`
and to `NODE_HANDLERS` but the author forgets the corresponding `NODE_DATA_MODELS` entry — there's
no test analogous to `nodeConfig.test.ts`'s registry drift guard for this dict — and the new node
type silently reintroduces #10: wrong-shaped data validates against whatever Union member happens
to fit, surfacing only as a confusing runtime `AttributeError` deep in a handler rather than a 422
at request time.

## 6. Duplicated JSON-unwrap loops

**File:** `backend/node_handlers.py:346`

`_tool_list` and `_tool_str` (~lines 346-401) are near-duplicate JSON-unwrap loops that differ only
in the terminal expected type (list vs str), each hardcoding the same retry depth of 4.

**Failure scenario:** A bug fix or depth change to the unwrap logic (e.g. handling one more level of
double-encoded JSON from a model response) has to be applied to both functions by hand; it's easy
to patch one and leave the identical defect in the other.

## 7. Safer LLM call pattern not applied to original LLM node

**File:** `backend/node_handlers.py:175`

`handle_llm_node` still has the pre-existing NOTES.md #4/#5 defects (hardcoded `max_tokens=4096`,
no `stop_reason` check, indexes `content[0]` instead of scanning blocks) even though this same diff
builds a safer pattern (`_call_tool`: streaming, stop_reason check, model-driven max_tokens) for the
new Partition pipeline — the safer helper is never applied to the original LLM node.

**Failure scenario:** A workshop participant or future feature adds another "send a prompt, get
text back" node handler and copies the existing `handle_llm_node` pattern (the only such example
wired into a non-Partition node) rather than `_call_tool`, reintroducing silent-truncation in a
third place instead of the diff fixing it once at the shared call site.

## 8. PartitionNode duplicates ReasoningNode's entire shell

**File:** `frontend/app/components/workflow/nodes/PartitionNode.tsx:1`

`PartitionNode.tsx` duplicates `ReasoningNode.tsx`'s entire card shell (panel wrapper, handles,
header with Settings/Trash2 buttons, `showConfig` toggle panel with nodrag/stopPropagation wiring,
footer summary line) with only the model options and a `supportsTemperature` gate added — no shared
"config-panel node shell" component exists.

**Failure scenario:** A future change to node chrome (e.g. fixing a nodrag propagation bug, or
adding an outputs-preview row) has to be hand-applied to at least three near-identical files
(Reasoning, Partition, and likely Rule/Output), and it's easy to update two and miss the third.

---

## Clean / out of scope

- No CLAUDE.md convention violations found.
- The new Partition node type is correctly wired through every registry: `nodeConfig.ts`,
  `nodes/index.ts`, `NODE_HANDLERS`, `NODE_DATA_MODELS`, and `handle_partition_node`.
- The path-traversal bug (NOTES.md #3) remains open but is untouched by this diff — confirmed
  still `xfail` in `backend/tests/test_security.py`, not newly introduced.
