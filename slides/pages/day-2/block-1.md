---
layout: image-right
image: https://cover.sli.dev
transition: slide-left
---

<div class="flex items-center justify-center h-full">
  <div class="text-4xl font-bold text-left">
    Block 1: 
    <br>
    Testing, Hooks & Code Review
    <br>
  </div>
</div>

---
layout: center
---

<br>

# _"The most important thing to get great results out of Claude Code is to give Claude a way to verify its work. If Claude has that feedback loop, it will 2-3× the quality of the final result."_

<br>

<p class="text-right text-gray-400 text-lg">— Boris, Anthropic</p>

---

## Verification Is Domain-Specific

___

**The "feedback loop" looks different for every kind of work:**

| **Domain**    | **Verification mechanism**                                   |
| ------------- | ------------------------------------------------------------ |
| Backend       | Run the test suite, type checker, linter                     |
| API           | `curl` the endpoint, check response shape                    |
| Frontend      | Take a screenshot, click through on browser / run Playwright |
| Data pipeline | Run on a sample, validate row counts and schema              |
| SQL           | Run `EXPLAIN`, check the plan                                |

---

## The Verification Loop is Your Backpressure

___

**Backpressure** = automated feedback mechanisms (tests, types, linters, hooks) that let agents detect and correct mistakes without you in the chair.

- <u>If you want agent autonomy, you need backpressure.</u> Otherwise you get a slop machine.
- <u>Verification from the spec, not the implementation.</u> If the agent writes both the code and the tests, you've moved the problem — define verification _before_ the code is written.
- <u>Tests + lints + types = the agent's verification loop.</u> The agent can't negotiate with a failing test.
- <u>Constraints > instructions.</u> Step-by-step prompts get fixated on the list. Better: _"here's what I want — work until these tests pass."_

---
layout: two-cols-header
---

## How Testing Is Changing with AI

___

::left::

**Traditional Testing:**

- Write code for new feature

- Manually click through UI to verify it works

- Write basic unit tests + a few key integration tests

- Submit PR → Code review feedback:
  - "What happens if the API returns an error?"
  - "Did you test with an empty array?"
  - "How does this handle null values?"

- Scramble to add more tests

::right::

**Agent-Assisted Testing:**

- Generate plan/spec first

- Write code for new feature

- Agent proposes tests (unit, integration, edge cases)

- Review and refine AI-generated tests

- Execute tests and summarize failures

- Fix bugs and repeat

- Submit PR with higher test coverage and quality

---

## Benefits/Outcomes of Agent-Driven Testing

___

- <u>Speed:</u> hours → minutes for comprehensive suites; faster debug + fix loops

- <u>Coverage:</u> high coverage achievable — but review tests for correctness, not counts

- <u>Quality:</u> catches scenarios you didn't think of; pinpoints exact failures

- <u>Efficiency:</u> fewer PR revision cycles, ship faster

---

## When to Write Tests

___

**Before coding (from spec/plan):**

- Generate acceptance tests that represent the spec's "done" criteria
- Start RED, work until GREEN

**While coding (per task):**

- Generate unit tests alongside each change or new feature
- Generate component integration tests for how pieces connect
- Regenerate or extend tests as-needed with code edits

**After first green (hardening):**

- Expand edge case testing and error conditions (explore scenarios you didn't consider)
- Other types as applicable: e.g., performance tests, model tests (non-deterministic)

---

## How to Define "All Green"

___

- Tests pass

- Linters pass

- Security checks pass (if applicable)

- Non-deterministic components reran N times (LLM flakiness)

---
layout: center
---

# Agent Designs Tests — Hands-On Demo [~10 mins]

---

## Agent Designs Tests — Hands-On Demo

___

**Part 1 — Backend node handlers:**

- Show the spec → ask Claude to enumerate expected behavior, failure modes, and boundary conditions for Input/Reasoning/Output nodes
- Generate tests into `backend/tests/test_node_handlers.py` (currently mostly TODO stubs)
- Execute: `pytest -m unit --cov=backend --cov-report=term-missing`
- Show coverage report — discuss gaps

**Part 2 — Frontend components:**

- Ask Claude to set up **Vitest + React Testing Library** in `frontend/`
- Agent picks **one component** (e.g., `RuleNode.tsx` from Block 3) and writes a component test (renders, props, interaction)
- Execute: `npm test`

---

## Challenge 5a: Agent-Driven Test Suite

___

**Scenario:** Develop unit and integration tests for the workflow execution backend, frontend node components, and the new PDF Processor functionality from Block 3.

**Task:**

**Backend (extend the hands-on demo):**

- Draft a testing plan: behavior per node + engine, failure modes (corrupt PDF, LLM 429, schema mismatch, timeout), boundaries (payload size, retry/backoff, fallback values)
- Agent designs comprehensive unit + integration test plan covering happy path + edge cases
- Agent writes tests, mocks the Anthropic client, fixtures for sample PDFs, and runs them
- **Coverage target: ≥85% on `backend/node_handlers.py` and the new partitioner**

**Frontend components:**

- Use the Vitest + RTL setup from the hands-on
- Agent writes component tests for **at least 2 node components** (Input, Reasoning, Output, or Rule)
- **Coverage target: ≥70% on `frontend/src/nodes/`**

---
layout: center
---

# Hooks and Guardrails

---

## Hooks — Deterministic Quality Gates

___

- **When to use: event-driven scripts that fire at lifecycle points.** Unlike `CLAUDE.md` instructions (advisory), hooks are <span v-mark.underline.red>deterministic</span> — use them for anything that _must_ happen.

- **Hook output controls flow:**
  - `exit 0` → proceed
  - `exit 2` → block, feed stderr to Claude as error

- **Example:** Using `PostToolUse` hook to format code (catches what agent missed before CI does.)

- Hooks can also be defined in **skill / subagent frontmatter** (only run when skill/subagent active)

---

## Hook Lifecycle Events

___

**Example Hooks:**

<div style="max-height: 380px; overflow-y: auto;">

| **Event**                     | **Fires when…**               | **Use it for**                       |
| ----------------------------- | ----------------------------- | ------------------------------------ |
| `PreToolUse`                  | Before any tool runs          | Block destructive commands           |
| `PostToolUse`                 | After a tool completes        | Format / lint after every edit       |
| `UserPromptSubmit`            | Before Claude sees the prompt | Inject project context               |
| `Stop` / `SubagentStop`       | Claude / subagent finishes    | Run tests                            |
| `PreCompact`                  | Before compaction             | Back up the transcript               |
| `SessionStart` / `SessionEnd` | Session begins / ends         | Load / save session-specific context |
| `Notification`                | Claude is waiting for input   | System notifications                 |

</div>

---

## Guardrails — Permissions & Settings

___

- **`/permissions`** — pre-allowlist commands you know are safe; check `.claude/settings.json` into git, share with team; rules: `Tool(specifier)` with wildcards (e.g., `Bash(npm run *)`, `Edit(/src/**)`); evaluation order: **deny > ask > allow**

- **Default mode** — Claude prompts on first use of each tool (safe baseline; gets tedious mid-session)

- **`acceptEdits` mode** — auto-accepts file edits + common shell (`mkdir`, `touch`, `mv`, `cp`) in your working directory

- **Auto Mode** — classifier evaluates each command:
  - Proceeds on low-stakes (rename, format, comment)
  - Pauses on high-stakes (delete, network, push)

- **Sandboxing:** `/sandbox` — OS-level isolation

- **`--dangerously-skip-permissions`** — equivalent to `--permission-mode bypassPermissions`; only in a sandbox / isolated env

---
layout: center
---

# Challenge 5b: Build Hooks for Deterministic Gates [~10 mins]

---

## Challenge 5b: Build Hooks for Deterministic Gates

___

**Live demo (~5 min):** builds hooks against the workshop project:

1. **`PreToolUse` — Bash validation** — block any `rm -rf`

**Pod task:**

- Pick a PostToolUse and Stop hook to add to the workshop project from the examples: https://code.claude.com/docs/en/hooks-guide
- Wire it into `.claude/settings.json`
- Validate it fires on the right event (trigger the event intentionally; check the audit log)
- Discuss: what does it block / log / notify?

---
layout: center
---

# Code Review

---

## Code Review Is the New Bottleneck

___

**Teams with high AI adoption:**

- **+30% tasks completed**
- **+98% pull requests merged**
- **+91% PR review time**
<div class="text-xs text-gray-600 mt-1">Faros AI data, 10,000+ developers across 1,255 teams</div>

**Two things are scaling exponentially: the _number_ of changes AND the _size_ of changes.**

- Humans already couldn't keep up at human-speed
- Reviewing AI-generated code requires _more_ effort than reviewing colleagues' code

<div class="mt-4 italic text-gray-600">
Shift the human checkpoint upstream — review specs, plans, and acceptance criteria.
</div>

---

## The Swiss-Cheese Model of Review

___

**No single gate catches everything. Stack imperfect filters until the holes don't align.**

<div class="flex justify-center mt-6">
  <img src="/images/Swiss_cheese_model.png" class="max-h-[380px]" />
</div>

---

## The Swiss-Cheese Model of Review

___

<br>

| Layer                                    | What it is                                                                                           | Where it lives                       |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------ |
| **1. Compare options**                   | 3 agents try differently; pick winner by smallest diff, fewest new deps, most tests passing          | Background agents                    |
| **2. Deterministic guardrails**          | Tests, type checks, linters, contract verification                                                   | Hooks, CI, tests                     |
| **3. Human-defined acceptance criteria** | behavior specs; humans define what "correct" means; machines verify                                  | The plan itself                      |
| **4. Permission systems**                | Granular tool access; auto-escalate on auth/schema/dependency changes                                | Hooks (`PreToolUse`), `/permissions` |
| **5. Adversarial verification**          | Implementer ≠ reviewer. Third agent tries to _break_ what the first built. Don't grade your own exam | Subagents/Skills, manual             |

---

## Code Review Workflows

___

- **Inline review** — `/code-review` slash command spawns parallel subagents for `CLAUDE.md` compliance, bug detection, historical context, PR-history alignment, code comments. Confidence-based scoring filters false positives.

- **GitHub** — code-review agents post PR comments automatically or on manual trigger; can apply suggested edits.

- **Bug review** — every bug independently reproduced and verified in a remote sandbox.

<br>

**Compounding Engineering pattern:** failed reviews → patterns → `CLAUDE.md` additions → next session avoids them.

---

## The Quality Gate Pipeline

___

<br>
<br>

```
UserPromptSubmit  → inject context, redact secrets
        ↓
PreToolUse        → block dangerous commands, validate SQL
        ↓
PostToolUse       → format, lint, type-check
        ↓
Stop              → run verification subagent, notify
        ↓
PR review agent   → posts findings on the PR
```

---
layout: center
---

# Challenge 5c: E2E UI Tests with Playwright MCP [~15 mins]

---

## Challenge 5c: E2E UI Tests with Playwright MCP

___

**Scenario:** The backend has tests now — but the only thing the user sees is the canvas. Wire up end-to-end UI verification via Playwright MCP so Claude can drive the browser and validate flows.

**Task:**

- **Set up Playwright:** install Playwright in `frontend/` and wire the Playwright MCP into Claude Code
  - `cd frontend && npm init playwright@latest`
  - `claude mcp add playwright npx @playwright/mcp@latest`
- **Generate the first test:** Claude writes an E2E spec for the input node (Input → Select File) — drag input node, select from uploads, verify
- **Run the test** → fix failures (selectors, timing, assertions)
- **Add a second test** drag the Reasoning node and connect Input -> Reasoning

**Deliverable:** Two passing Playwright specs checked into `frontend/tests/e2e/`.

---
layout: center
---

# Review Challenge 5c
