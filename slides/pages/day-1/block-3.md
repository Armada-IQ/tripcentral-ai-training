---
layout: image-right
image: https://cover.sli.dev
transition: slide-left
---

<div class="flex items-center justify-center h-full">
  <div class="text-4xl font-bold text-left">
    Block 3: 
    <br>
    Agentic Engineering Patterns
    <br>
  </div>
</div>

---

## The Endless Loop of Despair - The Anti-Pattern

___

**Cause:**

- Vague "build it all" prompt
- Large scale changes
- Unmanaged context

**Symptom:**

- Long unsupervised run or endless iteration/looping
- No tests/exit criteria evaluation
- <span v-mark.underline.red>ALL CAPS</span> (signals you’ve gone astray)

**Outcomes:**

- Giant 1,200-line PR
- Broken code or spaghetti code -> AI slop left everywhere
- Hours of backtracking/fixes

---

## The Compounding Loop
___

**Every session, every PR, every review makes the next one sharper**

<div class="my-8 mx-auto" style="max-width: 720px;">
  <div class="flex justify-center items-center gap-4">
    <div class="px-6 py-4 bg-gray-600 text-white rounded text-center text-lg">Plan</div>
    <div class="text-2xl text-gray-400">→</div>
    <div class="px-6 py-4 bg-gray-600 text-white rounded text-center text-lg">Delegate</div>
    <div class="text-2xl text-gray-400">→</div>
    <div class="px-6 py-4 bg-gray-600 text-white rounded text-center text-lg">Assess</div>
    <div class="text-2xl text-gray-400">→</div>
    <div class="px-6 py-4 bg-gray-700 text-white rounded text-center text-lg font-bold">Codify</div>
  </div>
  <div class="flex justify-center mt-1">
    <div class="relative h-6 border-l-2 border-r-2 border-b-2 border-gray-500 rounded-b-lg" style="width: 85%;">
      <span class="absolute -left-3 -top-3 text-2xl text-gray-400 leading-none">◀</span>
    </div>
  </div>
  <div class="text-center text-xs text-gray-300 italic mt-2">each codify sharpens the next plan</div>
</div>

* The <u>codify</u> step is what makes it compound — LLMs are stateless; capture lessons so the next session starts smarter
* <u>Where lessons live:</u> `CLAUDE.md`, project memory, and a `docs/` folder for richer context (we go deep in **Block 4**)
* <u>What tells you to codify:</u> tests, code review, and correcting bad behavior (we go deep in **Block 5**)


---

## Codify is a Sorting Decision
___

**Don't jam everything into `CLAUDE.md`**

<div style="max-height: 380px; overflow-y: auto; font-size: 0.78em;">

| **Lesson shape** | **Where it lives** | **Why** |
| --- | --- | --- |
| **Hard, universal convention** *("every node returns `{ status, data, error }`")* | `CLAUDE.md` | Loaded every session. Use sparingly — 10 specific > 100 generic |
| **Scoped convention** *("FE nodes follow pattern X")* | `.claude/rules/frontend.md` with `paths:` | Only loads when relevant — keeps `CLAUDE.md` lean |
| **Build/debug quirk** *("`uvicorn` must run from `backend/` so `.env` resolves")* | Auto-memory (`/memory`) | Claude captures it from your correction automatically |
| **Reasoning/architecture** *("why we chose in-memory state")* | `docs/decisions/NNNN-*.md` | Richer than a rule; Claude discovers via `@docs/...` |
| **Repeatable workflow** *("how I review a PR")* | `.claude/skills/<name>/SKILL.md` | Loads only when invoked; encodes a *procedure*, not a *rule* |
| **Executable spec** *("PDF extraction must handle nested sections")* | A test | Failures permanently teach the system |

</div>

---

## Additional Codification Methods
___

<br>

* <u>A `/codify` skill</u> — encode the codify prompt as a reusable workflow with dynamic context injection:

```markdown {*}{maxHeight:'220px'}
---
name: codify
description: Extract one lesson from recent work and propose where it belongs (CLAUDE.md, rule, docs, test, or skill). Use after finishing a feature or fixing a bug.
allowed-tools: Bash(git *), Read, Edit
---

## Inputs (auto-injected)
- Diff: !`git diff origin/main...HEAD`
- Existing path-scoped rules: !`ls .claude/rules/ 2>/dev/null`

## Workflow
1. Identify the single most impactful lesson from this work
2. Classify it as hard rule | scoped rule | docs entry | test | skill
3. Propose the exact diff. Wait for approval before applying
4. If approved, apply, then suggest pruning anything in CLAUDE.md this supersedes
```
<br>

* <u>A `codifier` subagent</u> — use when the analysis would pollute main context (long diffs, multi-file refactor, history full of corrections)

---

## Good Practices for Agentic Engineering

___

* <u>Seek teaching opportunities</u> — when you make a decision or fix a mistake, capture it. *"We prefer pattern X," "all nodes must use method Y."* Don't rely on the agent to rediscover it

* <u>Turn failures into enhancements</u> — every bug isn't just a fix; it's a chance to add a test and update the rule — "what would prevent this next time?" — before moving on

* <u>Keep context lean and specific</u> — *ten specific rules you follow beat 100 generic ones.* Don't copy generic CLAUDE.md files online — your rules should reflect *your* codebase and patterns. Prune as much as you grow

* <u>Verification to influence the process</u> — build verification (tests, observable acceptance criteria, mutli-agent review). When something comes back wrong, teach the system why

* <u>Build tools, not just code</u> — agents make engineering scaffolding cheap: log analyzers, test simulators, debug toggles, throwaway migration scripts.



---
layout: center
---

# Compounding Loops - Hands-on Demo [~15 mins]

---

## Implement a New Feature in ETL Anything

___

**Scenario:** Implement a Tier 2 feature using the full compounding loop
* Plan → Delegate → Assess → **Codify**
* The codify step is the new move — every iteration makes the next one sharper

**Task:**
* **Plan:** start with EPE
* **Delegate:** agent implements step-by-step
* **Assess:** ask agent to write + run tests
* **Codify:** capture one lesson into `CLAUDE.md`


---
layout: center
---

# Challenge 3: Make ETL Anything Understand Documents [~30 mins]

---

## Challenge 3: Make ETL Anything Understand Documents

___

**Scenario:**
Make ETL Anything actually understand documents. Ingest a PDF from the frontend, partition it into sections with metadata, generate a summary, and return structured JSON to the frontend.

**Required end-to-end behavior:**
* **PDF Partitioner node** (new logic node, BE) — extracts each section and emits `section_name`, `section_summary` (LLM-generated), `word_count`, `start_page`, `end_page` JSON
* **Document Summary node** — generates an overall `summary`; appends to the metadata JSON
* **Output** — returns full structured JSON to the frontend; renders in a side panel

**Stretch:**
* **Rule node** — route based on partition output (e.g., document with a "Termination" section → review branch; otherwise auto-approve)
* Validate output against a Pydantic schema before returning

**Acceptance:** Process a complex nested PDF (multi-level sections, footnotes, tables, embedded sub-docs). Parse as nested JSON.

---

## Challenge 3: Example Output

___

<br>

```json
{
  "summary": "A consulting services agreement between Acme Corp and Beta LLC governing a 12-month engagement, with monthly invoicing, Net 30 terms, mutual termination-for-convenience rights, and Tennessee governing law.",
  "sections": [
    {
      "section_name": "Executive Summary",
      "section_summary": "High-level overview of the agreement, including parties, effective date, and scope of services.",
      "word_count": 312,
      "start_page": 1,
      "end_page": 2
    },
    {
      "section_name": "Termination",
      "section_summary": "Either party may terminate for convenience with 30 days' written notice; immediate termination for material breach.",
      "word_count": 410,
      "start_page": 14,
      "end_page": 15
    }
  ]
}
```


---
layout: center
---

# Review Challenge 3
