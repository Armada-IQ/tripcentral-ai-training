---
name: codify
description: Extract one lesson from recent work and propose where it belongs (CLAUDE.md, rule, docs, test, or skill). Use after finishing a feature or fixing a bug.
allowed-tools: Bash(git *), Read, Edit
---

## Workflow

1. Review the diff between the current branch and `origin/main` to see what changed in this work, and check whether any path-scoped rules already exist under `.claude/rules/`.
2. Identify the single most impactful lesson from this work and the feedback I provided or tests that failed
3. Classify it: hard rule | scoped rule | docs entry | test | skill
4. Propose the exact diff. Wait for approval before applying
5. If approved, apply, then suggest pruning anything in CLAUDE.md this supersedes
