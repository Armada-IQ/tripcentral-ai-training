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

# Pod Challenge: Build the Full ETL Anything Pipeline

---

## Pod Challenge

___

**Scenario:** Compose everything you've built today — EPE, hooks, skills, subagents, audit logging — into a real production-shape pipeline on top of the workshop project.

- The **PDF Partitioner** carries over from Block 3
- Your **CLAUDE.md, skills, subagents** from Block 4 are in place
- Your **test suite + hooks** from Block 5 are wired in

---

## Challenge Spec — The 8 Components

___

<br>

<div style="max-height: 380px; overflow-y: auto;">

| Component                | Required behavior                                                                                                               |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------- |
| **PDF Partitioner Node** | Extract text from PDFs (multi-page). Handle corrupted files gracefully. Emit text + page metadata. _(Carry over from Block 3.)_ |
| **Quality Control Node** | Agent assesses output quality. Routes via Rule node: **auto-approve** (pass) OR **human review** (fail).                        |
| **Audit Logging**        | Log every backend agent/LLM input/output through the pipeline to a structured file (`logs/run-<id>.jsonl`). Viewable per-run.   |
| **Complete Testing**     | Agent-designed tests: BE unit + integration + FE component (Vitest) + Playwright E2E for the canonical flow.                    |

</div>

---

## Stretch: Pick One Tier 2 Feature

___

From `FEATURES.md`, layer in **one** Tier 2 feature your pod hasn't finished yet:

- **Filter / Transform node** (BE) — narrow LLM JSON output to a few fields, apply aggregations
- **Bulk PDF import** (FE+BE) — extends the Block 3 PDF work
- **Workflow import/export** (FE+BE) — round-trip canvas as JSON

---

## Deliverables

___

- **Working pipeline** on the ETL Anything app — end-to-end demo

- **Comprehensive test suite** — target 90% coverage on new code

- **Audit log artifact** (`logs/run-*.jsonl`) — viewable per pipeline run

- **Clean git history** — logical commits

- **2-minute demo presentation** per pod

- Provided **challenge documents** processed through your pipeline → leaderboard

---

## Pod Challenge: Example Output

___

<br>

<div style="max-height: 380px; overflow-y: auto;">

```json
{
  "summary": "...",
  "sections": [
    {
      "section_name": "Scope of Services",
      "section_summary": "Describes consulting services, deliverables, and timelines.",
      "word_count": 1240,
      "start_page": 6,
      "end_page": 11,
      "subsections": [
        {
          "section_name": "3.1 Discovery Phase",
          "section_summary": "Two-week stakeholder interviews and current-state assessment.",
          "word_count": 380,
          "start_page": 6,
          "end_page": 7
        },
        {
          "section_name": "3.2 Implementation Phase",
          "section_summary": "Eight-week build with bi-weekly demos and a final acceptance review.",
          "word_count": 860,
          "start_page": 8,
          "end_page": 11,
          "subsections": [
            {
              "section_name": "3.2.1 Deliverables",
              "section_summary": "Lists the four named deliverables and their acceptance criteria.",
              "word_count": 290,
              "start_page": 9,
              "end_page": 10
            }
          ]
        }
      ]
    }
  ]
}
```

</div>

---
layout: center
---

# Pod Demos & Leaderboard

---

## Pod Demos & Leaderboard

___

**Demo (~2 min):**

- What did you ship and how did you build it? (live demo of the canonical flow)
- What were the challenges?
- What was interesting/surprising?

**Run the leaderboard:**

- Instructor's held-out documents → each pod's pipeline
- Scores posted live: ship status, time-to-process, output quality on held-out documents
- Brief discussion of the patterns that succeeded

