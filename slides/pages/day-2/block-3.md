---
layout: image-right
image: https://cover.sli.dev
transition: slide-left
---

<div class="flex items-center justify-center h-full">
  <div class="text-4xl font-bold text-left">
    Block 3: 
    <br>
    Multi-Agent Orchestration
    <br>
  </div>
</div>

---

## Single Agent vs Multi-Agent

___

<br>
<br>

<table>
  <thead>
    <tr class="bg-gray-600 text-white">
      <th class="px-4 py-2 text-left">Single Agent (Sync)</th>
      <th class="px-4 py-2 text-left">Multi-Agent (Parallel + Async)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="px-4 py-2">Serial task execution</td>
      <td class="px-4 py-2">Parallel task execution</td>
    </tr>
    <tr>
      <td class="px-4 py-2">Context-switching overhead</td>
      <td class="px-4 py-2">"Delegate and continue" pattern</td>
    </tr>
    <tr>
      <td class="px-4 py-2">Best for: sequential, coupled work</td>
      <td class="px-4 py-2">Best for: independent, parallelizable slices</td>
    </tr>
  </tbody>
</table>

---

## Asynchronous Agents

___

<br>
<br>

<table>
  <thead>
    <tr class="bg-gray-600 text-white">
      <th class="px-4 py-2 text-left">Tool</th>
      <th class="px-4 py-2 text-left">Solves</th>
      <th class="px-4 py-2 text-left">Use when</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="px-4 py-2"><strong>Sub-agents</strong></td>
      <td class="px-4 py-2">Context overload + specialization</td>
      <td class="px-4 py-2">Research/analysis, specialized tasks, fan-out/fan-in delegation in one session</td>
    </tr>
    <tr>
      <td class="px-4 py-2"><strong>Manual parallel sessions</strong></td>
      <td class="px-4 py-2">Task coordination + sequencing</td>
      <td class="px-4 py-2">Multi-slice features where you want progress on each slice at once</td>
    </tr>
    <tr>
      <td class="px-4 py-2"><strong>Agent Teams</strong></td>
      <td class="px-4 py-2">Cross-agent coordination</td>
      <td class="px-4 py-2">Parallel agents that coordinate via shared tasks and centralized management, and inter-agent messaging</td>
    </tr>
    <tr>
      <td class="px-4 py-2"><strong>Cloud/remote sessions</strong></td>
      <td class="px-4 py-2">Anchored to local machine</td>
      <td class="px-4 py-2">Work you can delegate with a clear spec; long-running agents</td>
    </tr>
  </tbody>
</table>

---

## Git Worktrees for Multi-Agent Management

___

- A **worktree** is a separate working directory with its own files and branch, sharing the same repo history and remote as your main checkout. Run each Claude session in its own worktree and edits in one session never touch files in another.

- **Start a session in a worktree** with `--worktree` (or `-w`):
  - `claude --worktree feature-auth` → creates `.claude/worktrees/feature-auth/` on branch `worktree-feature-auth`
  - Run it again with a different name in another terminal for a second isolated session: `claude --worktree bugfix-123`
  - Omit the name and Claude generates one (e.g. `bright-running-fox`)

- **Mid-session:** ask Claude to _"work in a worktree"_ and it creates one with the `EnterWorktree` tool

- **Sub-agents** with `isolation: worktree` in frontmatter get their own worktree per invocation

- **`.worktreeinclude`** (gitignore syntax) tells Claude which gitignored files (e.g. `.env.local`) to copy into new worktrees

---

## Multi-Agent Workflow

___

Independent agents, each in its own tab, that ping you when they need attention.

**Setup:**

- Terminal tabs, each running an agent in its own worktree
- A few cloud sessions in the background for long-running async work
- System notifications on — when an agent needs you, it pings.

**Execution:**

- Plan on the lead session (EPE), decompose into independent slices with explicit interfaces
- Spawn each slice in its own worktree tab. Hand each a scoped `PLAN.md`
- Move to whichever tab pings you next — review, unblock, commit, redirect
- Lead agent handles merge

---
layout: center
---

# Hands-On: Multi-Agent Demo

---

## Hands-On: Multi-Agent Demo

___

**Scenario:** Take a multi-slice feature from the backlog (Tier 2 from `FEATURES.md`), spawn 3 worktree tabs.

**Live walkthrough:**

- Plan the feature on the lead session (EPE) → decompose into 3 independent slices with explicit interfaces
- Spawn 3 worktree tabs:
  ```
  claude --worktree slice-be-1
  claude --worktree slice-be-2
  claude --worktree slice-fe
  ```
- Hand each tab a scoped `PLAN.md`
- Move between tabs as `Notification` hooks fire — review, unblock, commit
- Integration step at the end: lead session merges the slices, runs the verification suite

---
layout: center
---

# Challenge 7: Multi-agent Work

---

## Challenge 7: Multi-agent Work

___

**Scenario:** The lead session does the EPE planning and decomposition. 2–3 tabs execute independent slices. The lead session integrates and ships.

**Default feature option — Quality Control + Routing Pipeline:**

- **Slice 1 (Quality Control node — BE):** new node that scores LLM output (in-scope vs out-of-scope) using a small Haiku call with structured output. Returns confidence + reasoning.
- **Slice 2 (Rule node — BE):** finish the Rule node so it routes based on the QC node's confidence (auto-approve if `confidence > 0.8`, else send to a `human_review` branch).
- **Slice 3 (Human Review UI — FE):** review queue page listing pending items with the QC reasoning surfaced; approve / override buttons.

**Or pick one of these alternative patterns:**

- Refactor a module across 3–4 files in parallel worktrees (one agent per file family)
- Run **3 implementations of the same small spec** across three tabs, compare, pick the best
- Kick off a **cloud / async session** at the start of the block on a non-trivial task

---
layout: center
---

# Review Challenge 7

---
layout: center
---

# Agent Teams

---

## Agent Teams: What & When

___

<br>

- A **lead** session coordinates a small team of teammates. Each teammate is a CC instance with own context window (not a subagent)
- **Unlike sub-agents:** teammates communicate **directly with each other** via inter-agent messaging — not just back through the lead
- A **shared task list** drives the work — the lead assigns, or teammates self-claim the next unblocked task (file-locked to avoid races)
- **Best for:**
  - Research / review where teammates challenge each other's findings
  - New modules where each teammate owns a piece without stepping on others
  - Debugging with **competing hypotheses** tested in parallel
  - Cross-layer changes (BE / FE / tests) with one owner per layer
- **Costs:** more tokens + coordination overhead than a single session
- **Experimental:** requires `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` in `settings.json`

---

## Sub-agents vs Agent Teams

___

<br>

<img src="/images/agentteams.png" class="mx-auto" style="max-height: 320px;" />

---

## Driving the agent team

___

<br>

- Spawn: _"Create an agent team to refactor X — one teammate per layer"_
- Size + model: _"Use 4 teammates, Sonnet for each"_
- Safety rail: _"Require plan approval before any teammate makes changes"_
- Direct message: cycles through teammates; type to send
- Wrap up: _"Clean up the team"_ (lead-only — shut down teammates first)

---
layout: center
---

# Challenge 8: Agent Teams

---

## Challenge 8: Agent Teams

___

**Scenario:** Stand up an agent team on the lead session, decompose a feature into independent slices, and let teammates run them in parallel.

**Setup once:**

- Add `"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"` to your `settings.json` `env` block
- Confirm `claude --version` is **2.1.32+**

**Default feature option — pick a Tier 2 feature from `FEATURES.md`** and have the lead spawn a team for it.

**Or pick an alternative pattern:**

- **Competing hypotheses debug:** spawn 2–3 teammates on a known bug, each testing a different theory, converge on the fix
- **Parallel research:** team explores a design question from architecture / UX / risk angles, then synthesize
- **Refactor across layers:** one teammate per file family, lead integrates

---
layout: center
---

# Review Challenge 8
