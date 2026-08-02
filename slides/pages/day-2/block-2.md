---
layout: image-right
image: https://cover.sli.dev
transition: slide-left
---

<div class="flex items-center justify-center h-full">
  <div class="text-4xl font-bold text-left">
    Block 2: 
    <br>
    Automations
    <br>
  </div>
</div>

---

## Types of Automations

___

<br>
<br>

<table>
  <thead>
    <tr class="bg-gray-600 text-white">
      <th class="px-4 py-2 text-left">Tool</th>
      <th class="px-4 py-2 text-left">What it does</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="px-4 py-2"><strong>/loop</strong></td>
      <td class="px-4 py-2">Re-run a prompt on an interval while the session is open</td>
    </tr>
    <tr>
      <td class="px-4 py-2"><strong>Reminders</strong></td>
      <td class="px-4 py-2">One-shot, single-fire prompt scheduling</td>
    </tr>
    <tr>
      <td class="px-4 py-2"><strong>Scheduled tasks (routines)</strong></td>
      <td class="px-4 py-2">Recurring or one-shot prompts on a schedule</td>
    </tr>
    <tr>
      <td class="px-4 py-2"><strong>/goal</strong></td>
      <td class="px-4 py-2">Keep working turn after turn until a condition is met</td>
    </tr>
  </tbody>
</table>

---

## Loop — Run a Prompt Repeatedly

___

The `/loop` bundled skill is the quickest way to run a prompt on repeat while the session stays open.

<br>

<table class="text-sm leading-tight">
  <thead>
    <tr class="bg-gray-600 text-white">
      <th class="px-3 py-0.5 text-left">What you provide</th>
      <th class="px-3 py-0.5 text-left">Example</th>
      <th class="px-3 py-0.5 text-left">What happens</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="px-3 py-0.5">Interval and prompt</td>
      <td class="px-3 py-0.5"><code>/loop 5m babysit PR #</code></td>
      <td class="px-3 py-0.5">Runs on a fixed schedule</td>
    </tr>
    <tr>
      <td class="px-3 py-0.5">Prompt only</td>
      <td class="px-3 py-0.5"><code>/loop babysit PR #</code></td>
      <td class="px-3 py-0.5">Claude picks the interval each iteration (1m–1h)</td>
    </tr>
    <tr>
      <td class="px-3 py-0.5">Nothing</td>
      <td class="px-3 py-0.5"><code>/loop</code></td>
      <td class="px-3 py-0.5">Built-in maintenance prompt (or your <code>loop.md</code>) runs</td>
    </tr>
  </tbody>
</table>

<br>

- Supported units: `s`, `m`, `h`, `d`. Seconds are rounded up to the nearest minute (cron has 1-minute granularity).
- You can pass another command as the prompt: `/loop 20m /review-pr 1234`
- **Stop a loop** by pressing `Esc` while it's waiting for the next iteration.

---

## Loop — Default Prompts and Customization

___

**Bare `/loop`** uses a built-in maintenance prompt (loop.md - can be customized):

- Continues any unfinished work from the conversation
- Tends to the current branch's PR — review comments, failed CI, merge conflicts
- Runs cleanup passes (bug hunts, simplification) when nothing else is pending

<br>

<table class="text-sm leading-tight">
  <thead>
    <tr class="bg-gray-600 text-white">
      <th class="px-3 py-0.5 text-left">Path</th>
      <th class="px-3 py-0.5 text-left">Scope</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="px-3 py-0.5"><code>.claude/loop.md</code></td>
      <td class="px-3 py-0.5">Project-level. Takes precedence.</td>
    </tr>
    <tr>
      <td class="px-3 py-0.5"><code>~/.claude/loop.md</code></td>
      <td class="px-3 py-0.5">User-level. Applies in any project without its own.</td>
    </tr>
  </tbody>
</table>

---
layout: center
---

# Challenge: Try Loop

---

## Challenge: Try Loop

___

**Scenario:** Pick something in this repo (or your own work) that would benefit from running on repeat — a polling check, a babysit job, a maintenance pass — and try `/loop` against it.

**Examples:**

- Fixed interval (`/loop 5m <prompt>`)
- Dynamic interval (`/loop <prompt>` — let Claude pick)
- Bare `/loop` with a `.claude/loop.md` you write yourself

**Outline in the review:** what you tried and how you could use the loop in your real workflow.

<br>

**Wrap up: ask Claude to check what scheduled tasks you have; ask Claude to cancel them**

---

## Reminders — One-Shot Tasks

___

For one-off reminders, Claude schedules a single-fire task that deletes itself after running.

<br>

```
remind me at 3pm to push the release branch
```

```
in 45 minutes, check whether the integration tests passed
```

<br>

- Claude pins the fire time to a specific minute and hour using a cron expression and confirms when it will fire.
- Times are interpreted in your **local timezone**.
- One-shot tasks survive `--resume` / `--continue` as long as their scheduled time hasn't passed.

---

## Goal — Keep Working Until a Condition Holds

___

`/goal` sets a completion condition. After **every turn**, a small fast model checks whether the condition holds. If not, Claude starts another turn instead of returning control to you. The goal **clears automatically** once met.

```
/goal all tests in test/auth pass and the lint step is clean
```

<br>

<table>
  <thead>
    <tr class="bg-gray-600 text-white">
      <th class="px-4 py-2 text-left">Approach</th>
      <th class="px-4 py-2 text-left">Next turn starts when</th>
      <th class="px-4 py-2 text-left">Stops when</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="px-4 py-2"><code>/goal</code></td>
      <td class="px-4 py-2">The previous turn finishes</td>
      <td class="px-4 py-2">A model confirms the condition is met</td>
    </tr>
    <tr>
      <td class="px-4 py-2"><code>/loop</code></td>
      <td class="px-4 py-2">A time interval elapses</td>
      <td class="px-4 py-2">You stop it, or Claude decides the work is done</td>
    </tr>
    <tr>
      <td class="px-4 py-2">Stop hook</td>
      <td class="px-4 py-2">The previous turn finishes</td>
      <td class="px-4 py-2">Your own script or prompt decides</td>
    </tr>
  </tbody>
</table>

<br>

Setting a goal **starts a turn immediately** — you don't need to send a separate prompt.

---

## Goal — Writing Effective Conditions

___

The evaluator judges the condition against **what Claude has surfaced in the conversation**.

**A good condition has:**

- **One measurable end state** — a test result, build exit code, file count, empty queue
- **A stated check** — how Claude should prove it, e.g. _"npm test exits 0"_
- **Constraints that matter** — anything that must not change on the way there, e.g. _"no other test file is modified"_

**Managing goals:**

- One goal active per session — a new `/goal` replaces the old one.
- `/goal clear` → remove an active goal early.
- To bound runtime, include a clause like _"or stop after 20 turns"_ in the condition itself.

---
layout: center
---

# Challenge: Set a Goal

---

## Challenge: Set a Goal

___

**Scenario:** Pick a piece of work with a verifiable end state and let `/goal` drive Claude until it gets there.

**Write a condition that includes:**

- A **measurable end state** Claude's own output can demonstrate (test result, build exit code, file count, empty queue)
- A **constraint** that matters (something that must not change on the way there)
- A **bound** — e.g. _"or stop after N turns"_

**Outline in the review:** what condition you set, what the evaluator's reasons looked like turn-to-turn, whether `/goal` cleared on its own or you had to `/goal clear`, and whether your condition was measurable enough.
