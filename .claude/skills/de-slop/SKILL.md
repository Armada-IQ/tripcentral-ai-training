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

```
Found 8 slop items
[1] DELETE NOTES.md (unnecessary doc)
[2] REMOVE src/api.py:15-20 (redundant comments)
[3] CLEAN src/user.py:45 (console.log)
[4] TRIM src/utils.py:12-25 (excessive docstring)
[5] FLAG tests/api_test.py:30 (5 mocks, review needed)
Select: 1 2 3 4 | 1-4 | all | none
```

### 3. Execute selection

- **Deletions**: `git rm {FILE}`
- **Code cleanup**: use Edit tool, show before/after
- **Flags**: show location, ask before touching

### 4. Summary

- Cleaned: e.g. 2 deleted, 12 comments removed, 3 docstrings simplified
- Flagged: e.g. tests/test_user.py:50-70 (mock-heavy)

## Safety

- Never remove: README.md, CONTRIBUTING.md, CHANGELOG.md, docs/\*\*
- When unsure: flag, don't delete
- Confirm with user if deleting >5 files or >50 lines
