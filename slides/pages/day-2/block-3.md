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

<table class="text-sm leading-tight">
  <thead>
    <tr class="bg-gray-600 text-white">
      <th class="px-3 py-0.5 text-left">Tool</th>
      <th class="px-3 py-0.5 text-left">Solves</th>
      <th class="px-3 py-0.5 text-left">Use when</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="px-3 py-0.5"><strong>Sub-agents</strong></td>
      <td class="px-3 py-0.5">Context overload + specialization</td>
      <td class="px-3 py-0.5">Research/analysis, specialized tasks, fan-out/fan-in delegation in one session</td>
    </tr>
    <tr>
      <td class="px-3 py-0.5"><strong>Manual parallel sessions</strong></td>
      <td class="px-3 py-0.5">Task coordination + sequencing</td>
      <td class="px-3 py-0.5">Multi-slice features where you want progress on each slice at once (worktree tabs, or agent view)</td>
    </tr>
    <tr>
      <td class="px-3 py-0.5"><strong>Agent Teams</strong></td>
      <td class="px-3 py-0.5">Cross-agent coordination</td>
      <td class="px-3 py-0.5">Parallel agents that coordinate via shared tasks and centralized management, and inter-agent messaging</td>
    </tr>
    <tr>
      <td class="px-3 py-0.5"><strong>Workflows</strong></td>
      <td class="px-3 py-0.5">Orchestration at a scale one conversation can't coordinate</td>
      <td class="px-3 py-0.5">Codebase-wide audits, N-file migrations, fix-until-green loops — the plan lives in a rerunnable script</td>
    </tr>
    <tr>
      <td class="px-3 py-0.5"><strong>Cloud/remote sessions</strong></td>
      <td class="px-3 py-0.5">Anchored to local machine</td>
      <td class="px-3 py-0.5">Work you can delegate with a clear spec; long-running agents</td>
    </tr>
  </tbody>
</table>

<div class="mt-4 italic text-gray-600">
The frame that ties these together is <strong>who holds the plan</strong> — Claude turn-by-turn (sub-agents), you across sessions (manual parallel / agent view), a lead agent (teams), or a script (workflows).
</div>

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

- **Background sessions isolate automatically** — before editing files, a dispatched session moves itself into a worktree under `.claude/worktrees/`, so parallel background sessions never write to the same checkout. Opt out per repo with `worktree.bgIsolation: "none"`

---

## Multi-Agent Workflow — Tab-and-Notify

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

## Agent View — Tab-and-Notify, Productized

___

`claude agents` is one screen for every session running in the background — the built-in version of the workflow on the previous slide.

- **Dispatch:** type a prompt and press `Enter` — each prompt starts its own background session as a row. `Shift+Enter` dispatches and attaches immediately; `@repo` targets a different directory

- **Move work you've already started:** `/background` (or `←` on an empty prompt) sends the session you're in to the background; `claude --bg "prompt"` dispatches straight from the shell

- **Monitor:** rows show state at a glance — working / needs input / idle / completed / failed — each with a one-line summary of what that session is doing, plus a linked PR label once it opens one

- **Peek and reply:** `Space` shows the question a blocked session is asking and lets you answer without attaching. `Enter` attaches to the full conversation and Claude recaps what you missed; `←` detaches

- **No terminal required:** a supervisor process keeps background sessions running after you close agent view or your shell, and they survive machine sleep

<div class="text-xs text-gray-600 mt-1">Research preview — requires Claude Code v2.1.139+</div>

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

- Dispatch the same three slices from **agent view** (`claude agents`) instead of terminal tabs
- Refactor a module across 3–4 files in parallel worktrees (one agent per file family)
- Run **3 implementations of the same small spec** across three tabs, compare, pick the best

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

- A **lead** session coordinates a small team of teammates. Each teammate is a full Claude Code instance with its own context window (not a subagent)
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

## Driving the Agent Team

___

<br>

- **Spawn:** _"Create an agent team to refactor X — one teammate per layer"_ — no setup step; the team forms when the first teammate spawns
- **Size + model:** _"Use 4 teammates, Sonnet for each"_ — teammates don't inherit the lead's `/model` selection; set **Default teammate model** in `/config`. They do inherit the lead's effort level
- **Safety rail:** _"Require plan approval before any teammate makes changes"_ — the teammate stays in read-only plan mode until approved, and the **lead** approves autonomously, so put your criteria in the prompt: _"only approve plans that include test coverage"_
- **Direct message:** select a teammate in the agent panel (up/down arrows, then `Enter`) and type to send
- **Wrap up:** shut down a teammate by name if you need to — the team's shared directories are cleaned up **automatically** when the session ends

---

## Agent Teams in Practice

___

- **Teammates are _not_ isolated in worktrees** — unlike agent view sessions and sub-agents. Two teammates editing the same file overwrite each other, so partition the work by file family

- **Quality gates for teams are hooks:** `TeammateIdle` (exit 2 sends feedback and keeps the teammate working), `TaskCreated` / `TaskCompleted` (exit 2 blocks the transition)

- **Reusable roles:** spawn a teammate _from a subagent definition_ — _"spawn a teammate using the code-reviewer agent type"_ — and it honours that definition's `tools` and `model`. Define the role once in Day 1 Block 4, use it as both.

- **Sizing:** start with **3–5 teammates** and **5–6 tasks each**. Three focused teammates outperform five scattered ones; task dependencies unblock automatically.

- **Permissions:** teammates start with the lead's permission mode and their prompts bubble up to the lead — pre-approve common operations in `/permissions` _before_ spawning

- **Limitations:** one team per session · no nested teams · the lead is fixed for the session · `/resume` doesn't restore in-process teammates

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
- Confirm `claude --version` is **2.1.178+**

**Default feature option — pick a Tier 2 feature from `FEATURES.md`** and have the lead spawn a team for it.

**Partition by file family** — teammates are _not_ isolated in worktrees, so give each one a different set of files to own.

**Or pick an alternative pattern:**

- **Competing hypotheses debug:** spawn 2–3 teammates on a known bug, each testing a different theory, converge on the fix
- **Parallel research:** team explores a design question from architecture / UX / risk angles, then synthesize
- **Refactor across layers:** one teammate per file family, lead integrates

---
layout: center
---

# Review Challenge 8

---

## Dynamic Workflows — Orchestration as Code

___

Claude writes a JavaScript script that orchestrates sub-agents, a runtime executes it in the background, and Claude's context holds only the final answer.

- **Same question — who holds the plan?** With sub-agents and teams, _Claude_ decides turn by turn what to spawn next and every result lands in a context window. A workflow script holds the loop, the branching, and the intermediate results itself — `agent()` spawns one sub-agent, `pipeline()` runs one per item in a list.

- **Scale:** dozens to hundreds of agents per run — up to 16 concurrent, 1,000 per run

- **Trigger one:** include **`ultracode`** in a prompt (or just say "use a workflow") · **`/effort ultracode`** lets Claude decide for every task in the session · **`/deep-research <question>`** is the bundled one

- **What it's for:** codebase-wide audits with findings adversarially verified · migrating N files in parallel · _"keep fixing `tsc --noEmit` errors until it passes or two rounds make no progress"_ · reviewing every changed file in a PR into one ranked summary

<div class="text-xs text-gray-600 mt-1">Requires v2.1.154+ on a paid plan. Workflow sub-agents always run in <code>acceptEdits</code> and inherit your tool allowlist.</div>
