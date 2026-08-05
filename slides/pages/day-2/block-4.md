---
layout: image-right
image: https://cover.sli.dev
transition: slide-left
---

<div class="flex items-center justify-center h-full">
  <div class="text-4xl font-bold text-left">
    Block 4: 
    <br>
    Pod Challenge & Wrap-up
    <br>
  </div>
</div>

---
layout: center
---

# Pod Challenge: API Docs → Working Integration

---

## The Brief

___

**Scenario:** You've been handed the **Allianz** API documentation and a key. Ship a prototype integration harness — and prove the documentation-to-working-code path is something an agent can do reliably.

**The booking pipeline** (each step feeds the next):

<div class="text-center text-xl my-4">
  <strong>Lookup</strong> &nbsp;→&nbsp; <strong>Offer</strong> &nbsp;→&nbsp; <strong>Policy</strong>
</div>

**What you're given:**

- Three **OpenAPI YAML** specs — one per endpoint in the sequence
- A **process document** describing the booking flow, with diagrams (hand the images to Claude too — it reads them)
- A **sandbox API key** — `.env` only, never committed

**Minimum bar:** Lookup working end-to-end. **Ideal:** all three chained.

---

## Spec & Deliverables

___

<br>

<div style="max-height: 380px; overflow-y: auto;">

| Component               | Required behavior                                                                                                                          |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| **Research pass**       | Agent reads all three specs + the process doc + images, and writes a short integration plan before any code. Plan mode / subagent per API. |
| **Typed client**        | Request/response models generated from the OpenAPI specs — not hand-transcribed. Auth, base URL, and timeouts configured from env.        |
| **Test harness UI**     | A form per step, a raw request/response viewer, and chained state — the Lookup response pre-fills the Offer call, and so on.               |
| **Error handling**      | Validation failures, auth failures, and expired/stale quotes surface as readable errors, not stack traces.                                 |
| **Audit logging**       | Every outbound request and inbound response logged to `logs/run-<id>.jsonl`. Redact the key. Viewable per run.                             |
| **Tests**               | Contract tests generated from the specs + mocked integration tests for the chained flow + one live smoke test against the sandbox.         |

</div>

<div class="mt-3 italic text-gray-600">
Same toolkit as this morning — CLAUDE.md, skills, subagents, hooks. The new muscle is <strong>spec-as-source-of-truth</strong>: the YAML is the contract, so the agent has something to verify itself against.
</div>

---

## Deliverables

___

- **Working prototype** — live demo of at least the Lookup call against the sandbox

- **Integration plan doc** — what the agent found in the specs before it wrote code

- **Audit log artifact** (`logs/run-*.jsonl`) — one file per harness run

- **Test suite** — contract + mocked integration, green

- **Clean git history** — logical commits, no key in the diff

- **2-minute demo presentation** per pod

---
layout: center
---

# Pod Demos & Wrap-up

---

## Pod Demos & Wrap-up

___

**Demo (~2 min):**

- What did you ship and how did you build it? (live call through the pipeline)
- How much of the client came from the spec vs. hand-written — and where did the agent go wrong?
- What were the challenges? What was interesting/surprising?

**Discussion:**

- Which parts of "documentation → integration" generalize to the next vendor API
- Where a human still has to be in the loop
- Brief discussion of the patterns that succeeded
