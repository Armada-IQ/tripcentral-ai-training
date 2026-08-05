# Scheduling: `BackgroundTasks` → a real task queue

Tier 3 exploratory item (`FEATURES.md`). Comparing FastAPI `BackgroundTasks`, Celery + Redis, RQ,
Arq, and Dramatiq for this app's needs, and recommending one.

**TL;DR:** keep `BackgroundTasks` for the workshop as it stands today — it's correctly used and the
app's actual load (one instructor-run backend, one workflow at a time) doesn't justify new infra.
If/when this needs to survive restarts, retry failed nodes, or run workflows on a recurring
schedule, **RQ** is the smallest step that solves it without touching `node_handlers.py`. **Celery
+ Redis** is the better long-term bet if the app ever outgrows a single small deployment. Arq and
Dramatiq are viable but each asks for something RQ doesn't (see below).

## Current state

`POST /api/workflows/execute` hands `execute_workflow_engine` to FastAPI's `BackgroundTasks`
(`backend/main.py:485-551`). That function is a plain `def`, not `async def` — deliberately, per
its own docstring (`main.py:391-400`): everything inside it (`fitz.open`, `anthropic_client
.messages.create`, file writes) is synchronous, so Starlette runs it in its threadpool instead of
awaiting it on the event loop. That's the right fix for the bug it addresses (NOTES.md #1) and
nothing here argues against it.

What that setup actually gives you:

- **No queue, no broker, no worker process.** "Background" means "a threadpool thread inside the
  same process that's serving HTTP requests," not a separate execution tier.
- **No durability.** `executions` and `node_results` are plain in-memory dicts (`main.py:50-51`).
  A restart — including the `--reload` that fires on every backend file save during dev — silently
  drops every in-flight and completed execution (NOTES.md #15). The frontend's poll then 404s.
- **No retry.** A transient Anthropic API error (rate limit, timeout, 529 overloaded) fails the
  node permanently on first attempt. Nothing retries it.
- **No scheduling of any kind.** Not a stripped-down version of it — it's absent. Every execution
  is triggered synchronously by an HTTP POST from the canvas. There is no cron, no recurring runs,
  no "run this at 2am," no delayed execution. This is new product surface, not a plumbing swap.
- **A soft concurrency ceiling.** Starlette's threadpool is backed by anyio's default capacity
  limiter (40 threads). Fine for a workshop; would need tuning or a real worker pool under load.
- **No observability.** No queue depth, no per-task timing, no failure dashboard — just whatever's
  in the server log and the one-shot `ExecutionStatus` object each execution overwrites.

## What to evaluate against

Pulled from this app's actual shape, not a generic checklist:

1. **Durability** — does a run survive a process restart/crash?
2. **Retry** — can a failed node (or failed run) be retried without re-running everything, given
   node handlers aren't idempotent (a retried Output node would overwrite or duplicate a file;
   NOTES.md #2/#30 already show the engine's state handling around partial failure is shaky)?
3. **Scheduling / cron** — first-class recurring or delayed execution, or does it need a bolt-on?
4. **Observability** — is there a dashboard/introspection story, or just logs?
5. **Fit with existing code** — every node handler in `node_handlers.py` is synchronous. Does the
   queue's worker model want sync functions (no change) or async ones (handlers need wrapping)?
6. **Ops complexity** — new infrastructure and processes a small team (or a workshop laptop) has to
   run, appropriate to the app's actual scale.

## Comparison

| | New infra | Durability | Retry | Native cron | Observability | Worker model | Handler changes needed |
|---|---|---|---|---|---|---|---|
| **BackgroundTasks** (current) | none | none (in-memory) | none | none | logs only | in-process thread | none |
| **Celery + Redis** | Redis + broker | yes (broker-backed) | mature (`autoretry_for`, backoff, max_retries) | yes (Celery Beat, separate process) | Flower (dashboard), events | sync (prefork) | none |
| **RQ** | Redis | yes (Redis-backed) | basic (`Retry(max=, interval=[...])`) | via `rq-scheduler` add-on | `rq-dashboard` (web UI) | sync | none |
| **Arq** | Redis | yes (Redis-backed) | good (`Retry(defer=...)`, `max_tries`) | yes, built in (`cron_jobs` in `WorkerSettings`) | none built-in; inspect via Redis/logs | async | wrap sync calls in `asyncio.to_thread` |
| **Dramatiq** | Redis or RabbitMQ | yes (broker-backed) | good, on by default (`Retries` middleware, backoff) | via `periodiq` add-on or APScheduler | Prometheus middleware (metrics, no UI) | sync (actor model) | none |

## Option notes

**Celery + Redis.** The industry default, and it shows: retry semantics, Beat for cron, Flower for
a real dashboard, and a worker model (prefork, synchronous tasks) that this app's handlers already
match with zero code change. The cost is real operational surface — a broker, a worker pool, and a
*separate* Beat process just to get scheduling, plus Celery's own configuration surface, which is
large. Worth it once this app has more than one deployment target or more than a handful of
concurrent users; probably more ceremony than a workshop backend needs today.

**RQ.** The simplest Redis-backed queue: a list, a worker that pops jobs and calls a plain Python
function. Sync-only execution model, so every handler in `node_handlers.py` moves over unchanged —
this is the smallest conceptual jump from what's there now. Retry support is coarser than Celery's
(a fixed list of backoff intervals, no exponential-backoff helper) and recurring/cron needs the
separate `rq-scheduler` package (community-maintained, does the job, less polished than Celery
Beat). `rq-dashboard` gives a serviceable web UI for free. Best fit if the goal is "fix durability
and add basic retry without re-architecting the handlers."

**Arq.** Async-native, built by the Pydantic author, and its `cron_jobs` support is the cleanest
built-in scheduling story of the four — no second process, just entries in `WorkerSettings`. The
catch: this app's actual execution work (`fitz.open`, the Anthropic SDK's *sync* client, file I/O)
is entirely blocking, and arq runs jobs as concurrent asyncio tasks on one event loop per worker —
call a blocking function directly inside a job and it stalls every other job on that worker. Each
handler call would need `await asyncio.to_thread(...)`, which is exactly the same instinct that
motivated keeping `execute_workflow_engine` a plain `def` today, just inverted. Not hard, but it's
a real touch to every handler, not a drop-in swap. No dashboard out of the box.

**Dramatiq.** Sync actor model like Celery/RQ (handlers unchanged), and its defaults are the most
"batteries-included" of the four — retries with backoff are on unless you turn them off. No native
cron; the community answer is the `periodiq` package or pairing with APScheduler, which is one more
moving part than Celery Beat or Arq's built-in cron. Ships a Prometheus metrics middleware rather
than a dashboard, which is a better fit if this app ever sits next to an existing
Prometheus/Grafana stack than if it doesn't.

## Recommendation

**Don't change anything for the workshop as it runs today.** `BackgroundTasks` is doing exactly
what it should for a single-instructor backend running one workflow at a time; the honest failure
mode (state lost on `--reload`) is a known, accepted, documented tradeoff (NOTES.md #15), not a bug
hiding here.

**If/when durability, retry, or recurring execution become real requirements, reach for RQ first.**
It's a Redis dependency and a worker process — the minimum new infrastructure any of these options
requires — in exchange for durable execution state and basic retry, with **zero changes to
`node_handlers.py`**. Add `rq-scheduler` when recurring workflow runs become an actual feature
request, not before.

**Move to Celery + Redis if the app graduates beyond a single small deployment** — multiple
backend instances, meaningfully more concurrent users, or a need for Flower-grade observability and
Beat-grade cron reliability. It's the more defensible choice for something that has to run
unattended in production; it's more than this app needs today.

**Arq is worth a second look only if the handlers get modernized to async anyway** (e.g. swapping
the Anthropic SDK client for its async variant as part of some other change) — at that point its
native cron support and Pydantic-native job schemas make it the cleanest of the four. Don't adopt
it just for scheduling and then wrap every handler in `asyncio.to_thread` to make it fit; that's
solving the sync/async mismatch with more code than RQ needs to solve the whole problem.

**Dramatiq** is a reasonable RQ alternative if the team specifically wants better default retry
behavior or already has Prometheus/Grafana running — otherwise RQ's dashboard and smaller
conceptual surface make it the easier sell for a workshop context.

## What actually changes if RQ gets adopted (sketch, not implemented)

- `main.py`'s `executions` / `node_results` dicts go away. Execution state moves into RQ's own
  Redis-backed job metadata plus a small result payload (the current `ExecutionStatus` shape,
  serialized) stored alongside it — this also incidentally fixes NOTES.md #15 (unbounded,
  non-durable in-memory state) as a side effect, not a goal.
- `POST /api/workflows/execute` calls `queue.enqueue(execute_workflow_engine, execution_id,
  workflow)` instead of `background_tasks.add_task(...)`. `execute_workflow_engine` itself and
  every function in `node_handlers.py` are untouched — they're still plain sync functions.
- `GET /api/executions/{id}/status` reads job status from RQ (`job.get_status()`, `job.result`)
  instead of the in-memory dict.
- A new `rq worker` process needs to run alongside `uvicorn` — one more thing to start locally and
  in whatever deploys this.
- **Retry needs judgment, not just a `Retry(...)` argument.** Node handlers aren't idempotent today
  — a retried Output node write could overwrite a file, and the engine's own state handling around
  partial failure has known issues (NOTES.md #2, #30: a child's exception unwinds through every
  ancestor's `except` and mis-attributes the failure). Retrying at the workflow level without
  fixing node-level idempotency and per-node failure attribution first would make failures *harder*
  to diagnose, not easier — that ordering matters more than which queue library is chosen.
- **Recurring schedules are a new feature, not a side effect of adding a queue.** Even with
  `rq-scheduler` wired up, the app still needs a data model for "this workflow runs on this cron
  expression," an API/UI to create and manage those schedules, and a way to distinguish a scheduled
  run's output from an ad-hoc one (the download endpoint already assumes one output per execution
  and picks `output_dir.iterdir()[0]` arbitrarily — NOTES.md #11 — recurring runs would compound
  that unless it's fixed first).
