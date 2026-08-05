---
name: ai-code-review
description: Review a diff for the failure modes specific to AI-generated code — hallucinated APIs and packages, spec drift, test theater, weakened quality gates, duplicated logic. Use before opening a PR on any change an agent wrote or drafted.
allowed-tools: Bash, Read, Grep, Glob, WebSearch, WebFetch
---

## Inputs (auto-injected)

- Diff: !`git diff origin/main...HEAD --stat && echo "---" && git diff origin/main...HEAD`
- Untracked: !`git ls-files --others --exclude-standard`

If the diff is empty, fall back to `git diff HEAD` (uncommitted work). If that is also empty, ask what to review.

## Principle

AI-generated code fails differently than human code. It is *fluent* — it reads well, names things sensibly,
and passes a skim. The defects are semantic, not stylistic: plausible logic that is subtly wrong, APIs that
don't exist, tests that assert the mock. Review for **behaviour, not appearance**. Nothing is verified until
you have run it or read the definition it points at.

Do not accept "it looks right." Every claim in this review must be backed by a file you read, a symbol you
resolved, or a command you ran.

---

## Step 0 — Establish context and risk lane

1. Read the repo's own conventions first: `CLAUDE.md`, and any of `NOTES.md` / `FEATURES.md` / `.claude/rules/`
   that exist. **Known-intentional gaps are not findings.** In this repo specifically, `FEATURES.md` items and
   anything marked `[assignment]` in `NOTES.md` are deliberate exercises — never report them as bugs.
2. Classify the change into a risk lane. This sets review depth for everything that follows:

   | Lane | Scope | Depth required |
   |---|---|---|
   | 🟢 Green | Docs, tests, fixtures, internal UI, small refactors | Steps 1, 5, 7 |
   | 🟡 Yellow | Business logic, API integrations, background jobs, data mapping | All steps |
   | 🔴 Red | Auth, payments, PII, migrations, public APIs, infra, file/path handling | All steps + line-by-line read of every changed hunk, not just the diff context |

3. State the lane and the reason in one line before reviewing. If any file in the diff qualifies for Red, the
   whole review is Red.

---

## Step 1 — Verification pass (do this before anything else)

This is the pass generic code review does not do, and it catches the highest-severity class of defect.
**Resolve every external reference to its definition.** Do not pattern-match on plausibility.

### Hallucinated code references

- [ ] Every imported symbol exists — open the module and confirm the name, don't assume
- [ ] Every method/function call exists **on the installed version**, with that signature and argument order
- [ ] Every config key, env var, CLI flag, and dict key is read somewhere else in the repo or documented upstream
- [ ] Every referenced file path, route, table, and column actually exists
- [ ] Cross-registry contracts stay in sync (in this repo: a node type added to `nodeConfig.ts` must exist in
      `NODE_HANDLERS`, and vice versa — the two registries are hand-synced with no shared schema)

```bash
# resolve what the diff newly imports, then confirm each one
git diff origin/main...HEAD -- ':!*.md' | grep -E '^\+\s*(import |from \S+ import|require\(|use )'
```

For anything you cannot resolve locally, look it up — `WebSearch`/`WebFetch` the official docs for the version
in the lockfile. A confidently-named method that returns no documentation is a hallucination until proven otherwise.

### Hallucinated / squatted dependencies (slopsquatting)

~20% of packages recommended by LLMs don't exist; attackers register the recurring names, so a fabricated
import can resolve to live malware. For **every** dependency added in this diff:

- [ ] The package exists under that exact canonical name (`npm view <pkg>` / `pip index versions <pkg>`)
- [ ] It is not a near-miss of a real package — check for conflations (`express-mongoose`), typo variants,
      and singular/plural or scope swaps against the package you'd actually expect
- [ ] Publish age and download counts are consistent with an established package, not one registered last week
- [ ] It is pinned in the lockfile, and the lockfile is committed in this diff
- [ ] It earns its place — a new dependency for something the stdlib or an existing dep already does is a finding

```bash
git diff origin/main...HEAD -- package.json requirements.txt pyproject.toml go.mod Cargo.toml
```

Any unresolvable dependency is a 🔴 blocking finding regardless of lane.

---

## Step 2 — Spec fidelity

AI implements a *plausible interpretation* of the request, which is not the same as the request.

- [ ] The diff satisfies the actual acceptance criteria — restate them, then map each to the code that delivers it
- [ ] Nothing silently dropped: a requirement acknowledged in a comment or docstring but not implemented
- [ ] No scope creep — files, refactors, abstractions, and "while I was in here" changes nobody asked for
- [ ] No unrequested behaviour changes to existing code paths (renamed fields, changed defaults, altered ordering)
- [ ] Comments and docstrings describe what the code *does*, not what an earlier draft did

---

## Step 3 — Security lens

Roughly 45% of AI-generated samples introduce an OWASP Top 10 issue; the recurring set is narrow enough to
check directly.

- [ ] **Input validation at the boundary** — external input validated before use, not deep inside the call stack
- [ ] **Injection sinks parameterized/escaped for the sink they reach** — SQL, shell, HTML, template, path, log
- [ ] **Path traversal** — user-controlled segments joined onto a directory must be resolved and confirmed
      inside the intended root (this repo joins `fileId`/`fileName` onto `uploads/` unchecked — treat both as untrusted)
- [ ] **AuthN/AuthZ on every new path** — new endpoints, routes, jobs, and data accessors enforce it the same
      way sibling paths do. AI reliably reproduces the shape of an endpoint and omits the guard.
- [ ] **No hardcoded secrets** in code, tests, fixtures, logs, or generated docs
- [ ] **Errors don't leak internals** — stack traces, SQL, and file paths stay out of user-facing responses
- [ ] **Insecure defaults** — permissive CORS, `verify=False`, disabled TLS checks, `debug=True`, wildcard perms
- [ ] If the change touches LLM calls: untrusted text reaching a prompt is treated as data, and model output
      reaching a sink (exec, SQL, HTML, file write) is validated — prompt injection and improper output handling

```bash
git diff origin/main...HEAD -- ':!*.md' | grep -inE "^\+.*((api[_-]?key|secret|token|password)\s*[:=]\s*['\"\`]|bearer [A-Za-z0-9]|sk-[a-z0-9]{8}|verify\s*=\s*False|debug\s*=\s*True|Access-Control-Allow-Origin.*\*)"
```

---

## Step 4 — Test integrity

Tests are the most likely place for the diff to be lying to you.

- [ ] Tests actually assert on behaviour — not `assert True`, not asserting a mock's return value, not
      asserting the function was called
- [ ] Mocks don't stub the thing under test — over-mocking (>3 patches in one test) means it passes regardless
- [ ] Failure paths covered: malformed input, empty/null, permission denied, network error, concurrency
- [ ] **No test was edited to match broken code.** Any changed assertion in an existing test needs a stated
      reason. This is the single highest-signal AI review check — check it every time.
- [ ] New behaviour has a test that fails without the change (verify by reverting the source hunk if cheap)
- [ ] Test names describe the case, and the body tests that case

```bash
git diff origin/main...HEAD -- '*test*' | grep -E '^-' | grep -E 'assert|expect'   # deleted assertions
```

---

## Step 5 — Quality-gate integrity

Agents under pressure to make a suite pass will disable the thing that's failing. Grep for it directly:

```bash
git diff origin/main...HEAD | grep -inE '\+.*(@?pytest\.mark\.(skip|xfail)|\.skip\(|\.only\(|# *type: *ignore|# *noqa|eslint-disable|@ts-(ignore|expect-error|nocheck)|\|\| true|set \+e|continue-on-error|--no-verify|except.*:\s*pass)'
```

- [ ] No new skips, ignores, or suppressions without an inline justification
- [ ] No loosened lint/type config, lowered coverage thresholds, or removed CI steps
- [ ] No swallowed exceptions (`except: pass`, empty `catch`, `.catch(() => {})`)
- [ ] No commands forced to succeed (`|| true`, `continue-on-error`)
- [ ] `--no-verify` was not used to get past hooks

---

## Step 6 — Architectural fit and duplication

Code duplication is up ~81% in the AI era, because a model that can't see your whole repo rewrites what it
can't find. Each of these looks fine in isolation and only hurts on integration.

- [ ] The new helper/util/type doesn't already exist — grep the repo for it before accepting it
- [ ] Follows existing module boundaries, naming, error handling, and data flow rather than inventing a parallel one
- [ ] No over-engineering: abstractions, config options, factories, or interfaces with one caller
- [ ] No parallel implementation of an existing pattern (a second HTTP client, second cache, second date util)
- [ ] Error handling matches how the rest of the codebase reports failures
- [ ] Consistent with the repo's stated invariants in `CLAUDE.md` (in this repo, e.g.: semantic CSS tokens only —
      zero hardcoded Tailwind palette classes in `app/`; model IDs carry no date suffix)

---

## Step 7 — Run it

Reading is not verification. Execute, and report actual output.

```bash
# backend
cd backend && pytest -q
# frontend
cd frontend && npm run lint && npm run build
```

- [ ] Lint, type check, and tests run — paste the real result, including failures
- [ ] For behaviour changes, exercise the actual path (this repo: upload a PDF from `docs/`, wire
      Input → Reasoning → Output, run the workflow, confirm the output downloads)
- [ ] If a check can't run, say so explicitly — never imply a gate passed that you didn't run

---

## Step 8 — Report

Rank by severity, most severe first. Every finding needs a concrete failure scenario — inputs or state that
produce the wrong result. If you can't write that scenario, you have a hunch, not a finding; drop it.

```
Lane: 🟡 Yellow — touches workflow execution logic
Ran: pytest (39 passed, all stubs) · npm run lint (clean) · npm run build (clean)

🔴 BLOCKING
[1] backend/node_handlers.py:88 — hallucinated API
    client.messages.stream_create() does not exist in anthropic 0.40; call raises AttributeError
    on every Reasoning node execution.

🟠 SHOULD FIX
[2] frontend/app/api/files/route.ts:31 — path traversal
    fileName="../../etc/passwd" escapes the uploads dir; no resolve-and-confirm check.

🟡 CONSIDER
[3] backend/main.py:142 — duplicate util
    formatDuration() reimplements utils/time.py:formatElapsed().

✅ VERIFIED CLEAN
    No new dependencies · no weakened gates · no edited assertions in existing tests
```

Then: for each blocking finding, prefer **fixing the prompt/spec and regenerating** over hand-patching the
symptom — a hand-patch leaves the root cause in place and the next generation reintroduces it.

---

## Escalation

For 🔴 Red-lane changes, or when the diff exceeds ~400 lines, run a second review with fresh eyes: dispatch a
subagent with the diff and this checklist, and reconcile its findings against yours. The reviewer that wrote
(or already read) the code is measurably worse at finding its defects than one seeing it cold. Report
disagreements rather than silently taking either side.

## Safety

- Never report a `FEATURES.md` exercise or `[assignment]`-tagged `NOTES.md` item as a bug
- Never claim a check passed without running it
- Don't fix while reviewing — report, then fix on approval
- Uncertain findings get flagged as uncertain, with what would settle it

---

## Sources

Practices in this skill are drawn from:
[metacto — AI-generated code review standards](https://www.metacto.com/blogs/establishing-code-review-standards-for-ai-generated-code) ·
[Snyk — package hallucinations](https://snyk.io/articles/package-hallucinations/) ·
[Snyk — slopsquatting mitigation](https://snyk.io/articles/slopsquatting-mitigation-strategies/) ·
[CSA — security risks in AI-generated code](https://cloudsecurityalliance.org/blog/2025/07/09/understanding-security-risks-in-ai-generated-code) ·
[Sonar — OWASP LLM Top 10 for code generation](https://www.sonarsource.com/resources/library/owasp-llm-code-generation/) ·
[BSWEN — reviewing AI-generated code](https://docs.bswen.com/blog/2026-04-09-ai-code-review-best-practices/) ·
[LeadDev — code maintainability in the AI era](https://leaddev.com/ai/code-maintainability-plummets-in-the-ai-coding-era) ·
[Brightsec — reviewing and approving AI-generated code](https://brightsec.com/blog/5-best-practices-for-reviewing-and-approving-ai-generated-code/)
