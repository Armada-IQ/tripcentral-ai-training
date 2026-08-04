---
layout: image-right
image: https://cover.sli.dev
transition: slide-left
---

<div class="flex items-center justify-center h-full">
  <div class="text-4xl font-bold text-left">
    Block 4: 
    <br>
    Rules, Skills & Subagents
    <br>
  </div>
</div>

---

## Overview: CLAUDE.md vs Skills vs Subagents

___

<br>

- **A non-obvious fact** you'd otherwise re-explain every session → **CLAUDE.md**
- **A procedure** you keep pasting into chat → **Skill**
- **A side task** that would flood your main context, or needs different tools/model → **Subagent**

<div style="max-height: 320px; overflow-y: auto; font-size: 0.75em;">

| Mechanism     | Loads when                                   | Cost                                                    | Concrete examples                                                                                                                                                       |
| ------------- | -------------------------------------------- | ------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **CLAUDE.md** | Every session, always                        | Permanent token cost                                    | _"API handlers live in `src/api/handlers/`"_ · _"Run tests with `npm test`"_ · _"Nodes follow pattern X"_                                                          |
| **Skill**     | When invoked (`/name` or auto)               | Description always in context; body only when invoked   | `/commit` (pre-approves `git add`/`commit`) · `/summarize-changes` (auto-injects `git diff HEAD`) · `/fix-issue 123` (arg-passing) |
| **Subagent** | When Claude delegates (or via `@agent-name`) | Runs in its own context window — returns only a summary | `code-reviewer` (Read/Grep/Glob, runs after edits) · `debugger` (Read/Edit/Bash, for test failures) · `db-reader` (Bash + hooks blocking non-SELECT) |

</div>

---

## CLAUDE.md Rules and Behavioral Guardrails

___

**Minimal Rules, Maximum Clarity**

- Approach rules with skepticism: <span v-mark.underline.red>not true guardrails</span>

- Keep rules minimal: start with none/few

- Add rules only to fix recurring issues or bad behavior

- Provide examples as appropriate, instead of abstract instructions

- Rules should enable, not restrict (generally)

---

## Writing Effective CLAUDE.md

___

**Loaded into every session — every token counts**

- **Hierarchy (Concatenated):** managed → user (`~/.claude/CLAUDE.md`) → project (`./CLAUDE.md` or `./.claude/CLAUDE.md`) → child directories → `CLAUDE.local.md` (gitignored)
- **Target ≤200 lines per file** — longer files reduce adherence
- **What goes in:** project overview, tech stack, key directories, system bash commands, _unbreakable_ conventions, gotchas Claude has hit before
- **What does NOT go in:** linter rules, exhaustive style guides, anything you'd enforce with a hook or formatter
- **Be specific:** _"API handlers live in `src/api/handlers/`"_
- **Imports:** `@path/to/file` to split content across multiple files (all files loaded)

<br>

**ETH Zurich research (Feb 2026):** LLM-generated context files _reduced_ task success rates by ~3% vs no file at all; human-written files improved by ~4%.


---

## AGENTS.md — Cross-Tool Standard

___

**Why two files exist:**

- `AGENTS.md` is the open standard
- `CLAUDE.md` is what Claude Code reads natively (not `AGENTS.md` by default — use `@AGENTS.md` to import or symlink)

**Recommended setup for mixed-tool teams:**
- `AGENTS.md` is canonical (the cross-tool source of truth)
- `CLAUDE.md` imports it (`@AGENTS.md`) and adds Claude-specific overrides below — or symlink `CLAUDE.md` → `AGENTS.md`
- `/init` reads existing `AGENTS.md`, `.cursorrules`, `.windsurfrules` and incorporates them when generating a new `CLAUDE.md`


---

## Give Claude a Map, Not an Encyclopedia

___

**OpenAI's reference pattern: short `AGENTS.md` (~100 lines) as the table of contents, structured `docs/` as the system of record**

**Why one big file fails:** the encyclopedia approach crowds out the actual task, *"everything important"* becomes noise, reducing agent adherence.

**The fix — progressive disclosure:** provide outline, navigate to deeper sources only when needed.

```text
AGENTS.md                   # ~100 lines, the map
ARCHITECTURE.md
docs/
├── design-docs/            # core beliefs, design rationale
├── exec-plans/             # active/, completed/, tech-debt-tracker.md
├── product-specs/          # one file per feature
├── references/             # llms.txt files for vendor docs
├── DESIGN.md
├── FRONTEND.md
├── PLANS.md
├── RELIABILITY.md
└── SECURITY.md
```

---

## Beyond CLAUDE.md: Path-Scoped Rules + Auto-Memory

___

**Two ways to keep CLAUDE.md lean while still loading the right context**
**`.claude/rules/` — path-scoped rules**

- Markdown files in `.claude/rules/<name>.md` — one topic per file
- `paths:` frontmatter only loads the rule when working with matching files
- E.g., `rules/frontend.md` with `paths: ["frontend/**/*.tsx"]` only loads when editing FE

<br>

**Auto-memory — Claude writes its own**

- Claude captures learnings automatically from your corrections (build commands, debugging insights, preferences)
- Per project; stored at `~/.claude/projects/<project>/memory/`
- Loaded into every session (first 200 lines or 25KB of `MEMORY.md`)
- View, edit, or disable with `/memory`

---
layout: center
---

# Hands-On: Refine your `CLAUDE.md` for ETL Anything

---

## Hands-On: Refine `CLAUDE.md` for ETL Anything

___

**Scenario:** Refine our `CLAUDE.md` with what we've learned.
**Task:**

- Audit the repo: `README.md`, FE/BE entry points, one or two core node implementations
- Refine your `CLAUDE.md` (~1 page, target ≤200 lines):
  - Project overview + tech stack
  - Key directories and common bash commands
  - Unbreakable conventions (node interface, schema-first patterns, where tests live)
  - Gotchas you've already hit (or could anticipate)
- **Add a path-scoped rule** in `.claude/rules/` for either frontend- or backend-specific guidance
- **Stretch:** open a fresh agent session and ask it to scaffold a new node — did it follow your conventions? Iterate based on what it got wrong

---

## Skills — Reusable Agentic Workflows

___

**When to use: reusable instructions/workflows that load only when invoked**

- **Bundled skills available out-of-the-box:** `/simplify`, `/debug`, `/batch`, `/loop`, `/claude-api` — no setup required
- **Custom skills live in `.claude/skills/<name>/SKILL.md`** (or `~/.claude/skills/` for personal)
- **Progressive disclosure:** at session start, Claude only sees each skill's _name and description_ — full content loads only when relevant
- **Pass arguments when invoking:** `/fix-issue 123` exposes `$ARGUMENTS` inside the skill
- **The description determines when it is invoked** — be specific:
  - ❌ _"Helps with documents"_
  - ✅ _"Use when working with PDF files and need to extract text and tables"_

---

## Skill Anatomy + Additional Configs

___

**Frontmatter controls invocation, tools, and execution context**

```yaml
---
name: deploy
description: Deploy the application to production
disable-model-invocation: true # only you can invoke (prevents auto-trigger)
allowed-tools: Bash(git *) Bash(npm *) # pre-approved tools
context: fork # run in subagent isolation
paths: ["src/**"] # auto-load when working in src/
---
```

- Dynamic context injection — `` !`<command>` `` runs shell commands to feed into the skill

- **`disable-model-invocation: true`** — for skills with side effects (`/deploy`, `/commit`)
- **`allowed-tools`** — pre-approve tools without permission prompts
- **`context: fork`** — runs in a subagent so verbose output doesn't pollute main context
- **Supporting files** — `SKILL.md` + `template.md` + `scripts/helper.py` for richer skills

---

## Example Skills for ETL Anything

___

<br>

<div style="max-height: 380px; overflow-y: auto;">

| **Skill**                    | **What it does**                                                                               |
| ------------------------ | ------------------------------------------------------------------------------------------ |
| `/code-review`           | Read/Grep/Glob-only subagent; reviews diff against a senior-reviewer rubric               |
| `/security-review`       | Scans diff for secrets, prompt-injection patterns, missing input validation                |
| `/grill-me`              | Interrogates you about a feature before drafting plan — closes the mental-model gap        |
| `/simplify`              | Reviews changed code for reuse, quality, efficiency; proposes simplifications              |
| `/commit-push-pr`        | Drafts conventional commit message, pushes, opens PR with template                         |
| `/run-workflow <fileId>` | Project-specific. Boots backend, POSTs sample workflow, polls status, prints summary       |
| `/postmortem <incident>` | Pulls logs from `backend/logs/`, drafts incident report from a template                    |
| `/migrate <node-type>`   | Generates new node type: BE handler, Pydantic model, FE component mirroring pattern, tests |

</div>

---

## Skill - Simple Example: De-Slop

___

<br>

```markdown {*}{maxHeight:'400px'}
---
name: de-slop
description: Remove AI-generated artifacts (stray notes, redundant comments, debug prints, mock-heavy tests) before opening a PR. Use after finishing a feature and before pushing.
allowed-tools: Bash(git *), Read, Edit
---

## Inputs (auto-injected)

- Diff: !`git diff origin/main...HEAD`

## Workflow

### 1. Detect slop patterns

#### Documentation slop

- [ ] Unnecessary .md files: `NOTES|PLAN|ARCHITECTURE|THOUGHTS|IDEAS|SCRATCH|TEMP|DEBUG|BRAINSTORM`
- [ ] Excessive docstrings (>5 lines for <10 line functions)
- [ ] Generic file headers with "Author: AI" or timestamps
- [ ] Keep: `README|CONTRIBUTING|CHANGELOG|LICENSE|docs/`

#### Comment slop

- [ ] Redundant comments (restates next line)
- [ ] AI placeholders: `# TODO: Add|Consider|Implement|Fix this later`
- [ ] Section dividers: `# ===== SECTION =====`
- [ ] Emoji in code comments: `# 🚀 Launch feature`
- [ ] Commented-out code blocks (>5 lines)

#### Code slop

- [ ] Debug statements: `console.log|print|debugger` (not in test files)
- [ ] Empty catch blocks or generic `pass`
- [ ] Unused imports
- [ ] Fake data without source citations
- [ ] Mock-heavy tests (>3 `@patch|mock|spy` per test)

#### Generic patterns

- [ ] `# Implementation goes here`
- [ ] `# Add your code here`
- [ ] `raise NotImplementedError("TODO")`
- [ ] Variables named `foo`, `bar`, `test`, `temp`, `data`, `result` without context

### 2. Present findings

Found 8 slop items
[1] DELETE NOTES.md (unnecessary doc)
[2] REMOVE src/api.py:15-20 (redundant comments)
[3] CLEAN src/user.py:45 (console.log)
[4] TRIM src/utils.py:12-25 (excessive docstring)
[5] FLAG tests/api_test.py:30 (5 mocks, review needed)
Select: 1 2 3 4 | 1-4 | all | none

### 3. Execute selection

**Deletions**: `git rm {FILE}`
**Code cleanup**: Use Edit tool, show before/after
**Flags**: Show location, ask if open file

### 4. Summary

✅ Cleaned: 2 deleted, 12 comments removed, 3 docstrings simplified
⚠️ Flagged: tests/test_user.py:50-70 (mock-heavy)

## Safety

- Never remove: README.md, CONTRIBUTING.md, CHANGELOG.md, docs/\*\*
- When unsure: flag, don't delete
- Confirm if deleting >5 files or >50 lines
```

---
layout: center
---

# Challenge 4a: Build a Skill Library

---

## Challenge 4a: Build a Skill Library

___

**Scenario:** Identify and encode the workflows you'll repeat into reusable skills.

**Task:**

- Design **2–3 skills** that would save your team time and encode key patterns in your workflow
- Pick from the example menu OR design your own — focus on what's actually repetitive _for you_
- For each skill:
  - Write a sharp, specific description (this is what triggers auto-invocation)
  - Define clear steps; include reference files / scripts where useful
  - Try **dynamic context injection** (`` !`<command>` ``) for at least one skill
  - Test it on the ETL Anything project
- Outline _when_ and _why_ to use each skill in the review

<div class="text-base italic text-gray-600 mt-3">
Best practice: maintain an internal marketplace with skills, treated like code: PRs, reviews, version history.
</div>

---
layout: center
---

# Review Challenge 4a

---

## Subagents — Isolated Specialists

___

**When to use: specialized/parallel tasks, run in their own context window with their own tools and model**

* **Set up with Claude** or write `.claude/agents/<name>.md` manually

* **YAML frontmatter:** e.g., `name`, `description`, `tools`, `disallowedTools`, `model`, `permissionMode`, `hooks`, `skills`, `memory`, `isolation`, `color`

* **Custom subagent example — `code-reviewer.md`:**
  * `tools: Read, Grep, Glob`, `permissionMode: plan`
  * System prompt: senior reviewer checklist (clarity, performance, security, error handling, test coverage)

* **Model routing per subagent = cost/speed optimization:**
  * `model: haiku` for cheap/fast classification · `model: opus` for hard reasoning · `model: inherit` to use parent's model

* **Skills can delegate to subagents** — `/review` skill to security/complexity subagents (`context: fork`)

---

## Built-in Subagents

___

| Built-in            | Tools                                   | Used when                                                                |
| ------------------- | --------------------------------------- | ----------------------------------------------------------------------- |
| **Explore**         | Read, Grep, Glob (no Write/Edit), Haiku | Codebase search and "where is X" questions. Fast, cheap, read-only.     |
| **Plan**            | Inherits parent model, read-only        | Plan Mode research before presenting a plan. |
| **general-purpose** | All tools, parent model                 | Multi-step tasks needing both research and action.                      |

---

## Subagent - Debugger Example

___

<br>

```markdown {*}{maxHeight:'400px'}
---
name: debugger
description: Debugging specialist for errors, test failures, and unexpected behavior. Use proactively when encountering any issues.
tools: Read, Edit, Bash, Grep, Glob
---

You are an expert debugger specializing in root cause analysis.

When invoked:
1. Capture error message and stack trace
2. Identify reproduction steps
3. Isolate the failure location
4. Implement minimal fix
5. Verify solution works

Debugging process:
- Analyze error messages and logs
- Check recent code changes
- Form and test hypotheses
- Add strategic debug logging
- Inspect variable states

For each issue, provide:
- Root cause explanation
- Evidence supporting the diagnosis
- Specific code fix
- Testing approach
- Prevention recommendations

Focus on fixing the underlying issue, not the symptoms.
```

---
layout: center
---

# Hands-On: Build a Custom Subagents

---

## Hands-On: Build a Custom Subagents

___

**Part 1 — Explore the built-ins.** Run Explore, Plan, and general-purpose agents on the ETL Anything repo.

**Part 2 — Build `code-reviewer` together:**

* **Tools:** `Read, Grep, Glob`
* **`permissionMode: plan`**
* **`memory: project`** — let it build up review patterns across sessions
* **System prompt:** senior reviewer checklist (clarity, performance, security, error handling, test coverage, `CLAUDE.md` compliance)


**Try it:** run the subagent on the Block 3 code changes — what did it catch?


---
layout: center
---

# Challenge 4b: Build a Subagent

---

## Challenge 4b: Build a Subagent
___

**Scenario:** Your team will own this codebase. Encode a specialist that saves you time.
**Task:** Pick ONE subagent to build with Claude — examples:
* **`log-reader`** — `Bash, Read`; scans `backend/logs/` for errors and performance bottlenecks
* **`test-runner`** — `Bash, Read`; runs tests and summarizes failure root causes
* **`docs-gardener`** — `Read, Edit`; scans `docs/` for stale content, opens fix-up PRs
* **`schema-validator`** — `Read, Bash`; checks node I/O against Pydantic schemas
* Or design your own based on a real pain point in your workflow

**Configure:**
* Restrict `tools` to the minimum needed and set `model:`
* Consider `memory: project` if it should learn over time

**Test it** on a real situation in the repo

**Outline in the review:** when to use it, what it caught, what was overkill

---
layout: center
---
# Review Challenge 4b
