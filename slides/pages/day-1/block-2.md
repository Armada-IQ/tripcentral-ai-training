---
layout: image-right
image: https://cover.sli.dev
transition: slide-left
---

<div class="flex items-center justify-center h-full">
  <div class="text-4xl font-bold text-left">
    Block 2: 
    <br>
    Core Agentic Engineering Framework
    <br>
  </div>
</div>

---

## Our Core Framework

___

**A foundational methodology for robust agent outputs - harness engineering, automations, and multi-agent scaling stack on top**

<div class="my-25">
  <div class="flex justify-center items-center gap-6">
    <div class="flex-1 max-w-xs">
      <div class="px-10 py-6 bg-gray-600 text-white rounded text-xl text-center">Explore</div>
    </div>
    <div class="text-3xl text-gray-400">→</div>
    <div class="flex-1 max-w-xs">
      <div class="px-10 py-6 bg-gray-600 text-white rounded text-xl text-center">Plan</div>
    </div>
    <div class="text-3xl text-gray-400">→</div>
    <div class="flex-1 max-w-xs">
      <div class="px-10 py-6 bg-gray-600 text-white rounded text-xl text-center">Execute</div>
    </div>
  </div>
</div>

---

## Our Core Framework

___

**A foundational methodology for robust agent outputs - harness engineering, automations, and multi-agent scaling stack on top**

<div class="my-15">
  <!-- Boxes with arrows -->
  <div class="flex justify-center items-center gap-6">
    <div class="flex-1 max-w-xs">
      <div class="px-10 py-6 bg-gray-600 text-white rounded text-xl text-center">Explore</div>
    </div>
    <div class="text-3xl text-gray-400">→</div>
    <div class="flex-1 max-w-xs">
      <div class="px-10 py-6 bg-gray-600 text-white rounded text-xl text-center">Plan</div>
    </div>
    <div class="text-3xl text-gray-400">→</div>
    <div class="flex-1 max-w-xs">
      <div class="px-10 py-6 bg-gray-600 text-white rounded text-xl text-center">Execute</div>
    </div>
  </div>
  
  <div class="flex justify-center items-start gap-6 mt-6">
    <ul class="flex-1 max-w-xs text-sm list-disc list-inside">
      <li>Understand the problem deeply</li>
      <li>Gather all relevant context</li>
      <li>Ask open-ended questions</li>
      <li>Pre-warm context window</li>
      <li>Explore approaches & trade-offs</li>
      <li>Challenge agent's conclusions</li>
      <li>Falsify hypotheses</li>
    </ul>
    <div class="w-12"></div> <!-- spacer for arrow -->
    <ul class="flex-1 max-w-xs text-sm list-disc list-inside">
      <li>Create detailed blueprint</li>
      <li>Reference existing patterns</li>
      <li>Scope plan appropriately</li>
      <li>Architecture and instructions</li>
      <li>Testing strategy & exit criteria</li>
      <li>Upstream human checkpoint</li>
    </ul>
    <div class="w-12"></div> <!-- spacer for arrow -->
    <ul class="flex-1 max-w-xs text-sm list-disc list-inside">
      <li>Agent executes each step</li>
      <li>Tests & lints as guardrails</li>
      <li>Commits at every "green"</li>
      <li>Update plan as needed</li>
      <li>Decoupled reviewer</li>
      <li>Codify lessons into rules</li>
    </ul>
  </div>
</div>

---

## How to Think About Plans

___

<div class="my-10">
  <div class="flex justify-center items-stretch gap-8">
    <div class="flex-1">
      <div class="px-12 py-10 bg-gray-600 text-white rounded-lg h-full">
        <div class="text-lg font-bold mb-3">Ephemeral Plans <span class="block text-gray-300 text-xs font-normal mt-0.5">Lightweight, in-session, disposable</span></div>
        <ul class="text-sm list-disc list-inside space-y-1">
          <li>Small or well-scoped changes</li>
          <li>Fits in one context window</li>
          <li>Lives in chat / plan mode</li>
          <li>No persistent artifact</li>
        </ul>
      </div>
    </div>
    <div class="flex-1">
      <div class="px-12 py-10 bg-gray-600 text-white rounded-lg h-full">
        <div class="text-lg font-bold mb-3">Persistent Plans <span class="block text-gray-300 text-xs font-normal mt-0.5">First-class artifacts, checked into the repo</span></div>
        <ul class="text-sm list-disc list-inside space-y-1">
          <li>Complex, architectural, or multi-session work</li>
          <li>Living document: progress + decision log + retrospective</li>
          <li>Self-contained: a fresh thread could execute it</li>
        </ul>
      </div>
    </div>
  </div>
</div>

---
layout: center
---

# Explore Phase

---

## Explore Phase

____

**Your goal: Fill the context window with high-value task-relevant information**

Think of AI as a panel of staff/principal engineers to support your architecture review:

* Understands your codebase
* Expert across all technologies
* Available for unlimited questions
* Ask all questions and explore all ideas here 
* Try to falsify or think about how your ideas will fail

---

## Explore Phase

____

**What to Do:**

* Search for similar implementations in your code
* <span v-mark.underline.red>Explore options and trade-offs</span>
* Gather external resources (API docs, examples)
* Error messages and logs
* Constraints and acceptance criteria
* Can use other bigger/thinking models (e.g., Opus 4.7) for pure exploration, summarize back
* Can use single thread for Explore -> Plan (keep high-value context)



---

## Explore Phase

____

**Example questions:**

<div class="my-4">
  <div class="grid grid-cols-2 gap-4">
    <div class="px-8 py-6 bg-gray-600 text-white rounded-lg">
      <div class="text-base font-bold mb-3">Codebase + precedent</div>
      <ul class="text-sm list-disc list-inside space-y-1">
        <li>"What files/patterns in our codebase are relevant?"</li>
        <li>"Has this been attempted before? Anything in git history?"</li>
      </ul>
    </div>
    <div class="px-8 py-6 bg-gray-600 text-white rounded-lg">
      <div class="text-base font-bold mb-3">Approaches + trade-offs</div>
      <ul class="text-sm list-disc list-inside space-y-1">
        <li>"What are different implementation approaches?"</li>
        <li>"What are the trade-offs of each?"</li>
      </ul>
    </div>
    <div class="px-8 py-6 bg-gray-600 text-white rounded-lg">
      <div class="text-base font-bold mb-3">Risk + failure modes</div>
      <ul class="text-sm list-disc list-inside space-y-1">
        <li>"What would break if we did X? If I did Y, would it still work?"</li>
        <li>"What edge cases should I consider?"</li>
      </ul>
    </div>
    <div class="px-8 py-6 bg-gray-600 text-white rounded-lg">
      <div class="text-base font-bold mb-3">Acceptance</div>
      <ul class="text-sm list-disc list-inside space-y-1">
        <li>"What does 'done' look like? What would I observe to know this works?"</li>
        <li>"Do you see any existing issues with Z today?"</li>
      </ul>
    </div>
  </div>
</div>

---

## Explore Phase

____

**Explore Phase doesn't end after Step 1: Use it for iterative refinement:**
* Ask yourself, has AI seen this type of code before online → good gauge of why it’s struggling

* Ask yourself, is the model incapable of doing this (model’s fault) or did <span v-mark.underline.red>I somehow mess up</span> the context window (my fault)? What’s missing/confusing? <span v-mark.underline.red>What do I need to do to make it work?</span>

* Try multiple approaches (first attempt may not work)

* Provide specific feedback

* Switching models may help

---
layout: center
---

# Plan Phase

---

## Plan Phase

____

**Your goal: Create the initial execution blueprint**

* Still in same context window as Explore

* Capture at the top: Explore summary + acceptance criteria

* Artifact format depends on tier: chat thread (ephemeral) or `plan.md` (persistent)

* Write for someone unfamiliar with Explore - can a new thread be built from it?

* Review the plan before code is written — this is the human checkpoint


---

## Plan Phase

____

**What Makes a Good Plan:**
* Context summary and key findings from Explore

* Clear checklist of edits: with specific files/functionalities, patterns to mirror, and execution order

* Testing strategy: what tests to write, what must pass, commands to run

* Acceptance criteria: behavior-based, what the user observes when done

* <span v-mark.underline.red>Minimize assumptions</span> the model has to make


---

## Plan Phase

____

**Review your Plan:**
* Opportunity to treat this as another architecture review

* Does it make sense? <span v-mark.underline.red>Is it exactly what you expected?</span>

* Try to break it: better approaches? failure modes? risks?

* Is the sequencing correct/effective?

* Anything missed?

* Iterative process


---
layout: center
---

# Execute Phase

---

## Execute Phase

___

**Your goal: Agent implements plan and verifies functionality**

* Agent executes one step at a time

* Depending on scope/risk, human review after each step of the plan vs. at the end

* Tests + lints are the verification loop — the agent knows when each step is done

* Update plan with learnings

<div class="mt-12 italic text-base text-gray-600">
"Give the agent a way to verify its work — it 2–3× the quality of the final result." — Boris Cherny, creator of Claude Code
</div>

---

## Execute Phase

___

**Traditional Step-by-Step Execution Process:**
* Feed it next step from plan

* Agent reads relevant files

* Agent implements changes

* Agent runs linters/tests (and fixes failures)

* You review changes (depending on scope/risk)

* Incremental commit (depending on granularity)

* Update plan with notes

* Repeat

---

## Execute Phase
___

**Why commit at every "green"**
* "Green" = tests pass + lints clean + a logical boundary
* Each green commit is a durable savepoint — across sessions, models, and tools
* `/rewind` helps in-session, but commits survive context resets
* Cadence depends on plan granularity and risk
* Bias toward more frequent and logical commits


---
layout: center
---

# EPE Framework - Hands-on Demo [~10 mins]

---

## Implement a New Feature in ETL Anything

___

**Scenario:** Implement a Tier 2 Feature in ETL Anything
* Practice exploration vs planning vs execution for higher complexity features

**Task:** 
* EPE to implement new feature
* Requires both FE + BE functionality updates
* Run the system and validate outputs

---
layout: center
---

# Challenge 2: Build + Scope from the Backlog [~20 mins]

---

## Challenge 2: Build + Scope from the Backlog

___

**Scenario:** The PM added higher complexity features to the backlog, plus a few open architecture questions blocking what comes next.
* Your job: **ship one feature now** and **scope one open question** so the team can move on it next sprint.

**Task:** From `FEATURES.md`, pick **one Tier 2 feature** (build) and **one Tier 3 topic** (research).
* **Tier 2 — Ship the feature:**
  * Apply the full EPE loop
  * Hit the feature's acceptance criteria; validate end-to-end in the running app
* **Tier 3 — Scope the question:**
  * Use Explore-mode rigor: web search, multi-model, falsify your own conclusions
  * Produce the deliverable doc with options compared, trade-offs, a recommendation with justification, and an implementation plan
* Be ready to demo the Tier 2 build and walk through the Tier 3 recommendation.

---
layout: center
---

# Review Challenge 2
