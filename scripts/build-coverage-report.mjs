#!/usr/bin/env node
/**
 * Merge the two stacks' coverage output into one page.
 *
 * Reads:
 *   backend/coverage.json                  (coverage.py, via pytest --cov-report=json)
 *   frontend/coverage/coverage-summary.json (v8, via vitest --coverage)
 *
 * Writes:
 *   coverage-report.html
 *
 * Zero dependencies on purpose — this runs straight from `node` with whatever
 * is already installed, so it cannot rot separately from the test suites.
 */

import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const BACKEND_JSON = join(ROOT, "backend", "coverage.json");
const FRONTEND_JSON = join(ROOT, "frontend", "coverage", "coverage-summary.json");
const OUT = join(ROOT, "coverage-report.html");

/**
 * Which capability each file implements, keyed to the plan's coverage map, so
 * a low percentage can be read as "which part of the product is thin" rather
 * than just "which file is thin".
 */
const CAPABILITIES = {
  "main.py": "B1–B4, B10, B11 — graph validation, dispatch, traversal, orchestration, HTTP surface",
  "node_handlers.py": "B5–B8, B12 — PDF ingest, LLM call, partition, output write, path handling",
  "scripts/word_count.py": "B9 — deterministic section measurement (pages, word counts)",
  "app/api/files/route.ts": "F5 — uploads listing and storage",
  "app/api/workflows/execute/route.ts": "F6 — execute proxy",
  "app/api/executions/[id]/status/route.ts": "F7 — status proxy",
  "app/api/executions/[id]/download/route.ts": "F8 — download proxy",
  "app/components/workflow/workflowPayload.ts": "F2, F3 — submitted payload + edge styling",
  "app/components/workflow/nodeConfig.ts": "F1 — node registry and data mappers",
  "app/components/workflow/Sidebar.tsx": "F10 — The Garage palette",
  "app/components/workflow/WorkflowCanvas.tsx":
    "F4 — run/poll/download lifecycle (mostly exercised by Playwright, which is not instrumented)",
  "app/components/workflow/nodes/InputNode.tsx": "F9 — Cargo node",
  "app/components/workflow/nodes/ReasoningNode.tsx": "F9 — ECU Tune node",
  "app/components/workflow/nodes/PartitionNode.tsx": "F9 — Chop Shop node",
  "app/components/workflow/nodes/RuleNode.tsx": "F9 — Junction node",
  "app/components/workflow/nodes/OutputNode.tsx": "F9 — Finish Line node",
};

/** Bugs pinned as expected-to-fail, so the report never reads as "all clear". */
const XFAILS = [
  ["NOTES.md #2", "Fan-in drops every parent but the first", "backend/tests/test_engine.py", 2],
  ["NOTES.md #3", "Path traversal on file read and file write", "backend/tests/test_security.py", 4],
  ["NOTES.md #4", "Truncated LLM output written as complete", "backend/tests/test_node_handlers.py", 1],
  ["NOTES.md #5", "Non-text first content block yields an empty file", "backend/tests/test_node_handlers.py", 1],
  ["NOTES.md #7", "Empty upstream output misreported as no input", "backend/tests/test_node_handlers.py", 3],
  ["NOTES.md #9", "Edges to filtered-out Rule nodes are still submitted", "frontend/tests/unit/workflowPayload.test.ts", 1],
  ["NOTES.md #18", "Progress never reaches its total on a failed run", "backend/tests/test_engine.py", 1],
  ["NOTES.md #21", "Duplicate node ids collapse silently", "backend/tests/test_workflow.py", 1],
  ["unreported", "A failure re-marks completed ancestors, hiding the real culprit", "backend/tests/test_workflow.py", 1],
];

const pct = (covered, total) => (total === 0 ? 100 : (covered / total) * 100);

function readJson(path, label) {
  if (!existsSync(path)) {
    console.error(`\nMissing ${label}: ${relative(ROOT, path)}`);
    console.error("Run scripts/coverage.sh to generate both reports first.\n");
    process.exit(1);
  }
  return JSON.parse(readFileSync(path, "utf8"));
}

function backendRows(data) {
  return Object.entries(data.files)
    .filter(([, file]) => file.summary.num_statements > 0)
    .map(([name, file]) => {
      const s = file.summary;
      return {
        name,
        statements: { covered: s.covered_lines, total: s.num_statements },
        branches: { covered: s.covered_branches, total: s.num_branches },
        // coverage.py has no per-function metric; line == statement coverage here.
        functions: null,
        lines: { covered: s.covered_lines, total: s.num_statements },
        missing: file.missing_lines ?? [],
      };
    })
    .sort((a, b) => a.name.localeCompare(b.name));
}

function frontendRows(data) {
  const base = join(ROOT, "frontend") + "/";
  return Object.entries(data)
    .filter(([key]) => key !== "total")
    .map(([absolute, m]) => ({
      name: absolute.startsWith(base) ? absolute.slice(base.length) : absolute,
      statements: { covered: m.statements.covered, total: m.statements.total },
      branches: { covered: m.branches.covered, total: m.branches.total },
      functions: { covered: m.functions.covered, total: m.functions.total },
      lines: { covered: m.lines.covered, total: m.lines.total },
      missing: [],
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

/** Collapse a run of consecutive numbers into "12-18" form. */
function ranges(numbers) {
  if (!numbers.length) return "";
  const out = [];
  let start = numbers[0];
  let prev = numbers[0];
  for (const n of numbers.slice(1)) {
    if (n === prev + 1) {
      prev = n;
      continue;
    }
    out.push(start === prev ? `${start}` : `${start}-${prev}`);
    start = prev = n;
  }
  out.push(start === prev ? `${start}` : `${start}-${prev}`);
  return out.join(", ");
}

const escape = (s) =>
  String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

function tone(value) {
  if (value >= 90) return "high";
  if (value >= 75) return "mid";
  if (value >= 50) return "low";
  return "bad";
}

function metricCell(metric) {
  if (!metric || metric.total === 0) return `<td class="num muted">—</td>`;
  const value = pct(metric.covered, metric.total);
  return `<td class="num ${tone(value)}">${value.toFixed(1)}<span class="frac">${metric.covered}/${metric.total}</span></td>`;
}

function rowHtml(row) {
  const value = pct(row.statements.covered, row.statements.total);
  const capability = CAPABILITIES[row.name] ?? "";
  return `<tr>
  <td class="file"><code>${escape(row.name)}</code>${capability ? `<span class="cap">${escape(capability)}</span>` : ""}</td>
  ${metricCell(row.statements)}
  ${metricCell(row.branches)}
  ${metricCell(row.functions)}
  ${metricCell(row.lines)}
  <td class="bar"><span class="track"><span class="fill ${tone(value)}" style="width:${value.toFixed(1)}%"></span></span></td>
  <td class="missing"><code>${escape(ranges(row.missing))}</code></td>
</tr>`;
}

function totalsFor(rows) {
  const sum = (key) =>
    rows.reduce(
      (acc, row) => {
        const m = row[key];
        if (!m) return acc;
        return { covered: acc.covered + m.covered, total: acc.total + m.total };
      },
      { covered: 0, total: 0 },
    );
  return {
    statements: sum("statements"),
    branches: sum("branches"),
    functions: sum("functions"),
    lines: sum("lines"),
  };
}

function statTile(label, metric) {
  if (!metric || metric.total === 0) {
    return `<div class="tile"><span class="tlabel">${label}</span><span class="tvalue muted">—</span></div>`;
  }
  const value = pct(metric.covered, metric.total);
  return `<div class="tile">
  <span class="tlabel">${label}</span>
  <span class="tvalue ${tone(value)}">${value.toFixed(1)}<i>%</i></span>
  <span class="tfrac">${metric.covered} / ${metric.total}</span>
</div>`;
}

function stackSection(title, subtitle, rows, reportLink) {
  const totals = totalsFor(rows);
  return `<section class="stack">
  <div class="stack-head">
    <div>
      <h2>${title}</h2>
      <p class="sub">${subtitle}</p>
    </div>
    <a class="drill" href="${reportLink}">Line-by-line report →</a>
  </div>
  <div class="tiles">
    ${statTile("Statements", totals.statements)}
    ${statTile("Branches", totals.branches)}
    ${statTile("Functions", totals.functions)}
    ${statTile("Lines", totals.lines)}
  </div>
  <div class="scroll">
    <table>
      <thead><tr>
        <th>File</th><th class="num">Stmts</th><th class="num">Branch</th>
        <th class="num">Funcs</th><th class="num">Lines</th><th>Coverage</th><th>Uncovered lines</th>
      </tr></thead>
      <tbody>${rows.map(rowHtml).join("\n")}</tbody>
    </table>
  </div>
</section>`;
}

const backend = readJson(BACKEND_JSON, "backend coverage");
const frontend = readJson(FRONTEND_JSON, "frontend coverage");

const beRows = backendRows(backend);
const feRows = frontendRows(frontend);
const beTotals = totalsFor(beRows);
const feTotals = totalsFor(feRows);

const combined = {
  statements: {
    covered: beTotals.statements.covered + feTotals.statements.covered,
    total: beTotals.statements.total + feTotals.statements.total,
  },
  branches: {
    covered: beTotals.branches.covered + feTotals.branches.covered,
    total: beTotals.branches.total + feTotals.branches.total,
  },
  lines: {
    covered: beTotals.lines.covered + feTotals.lines.covered,
    total: beTotals.lines.total + feTotals.lines.total,
  },
};

const xfailTotal = XFAILS.reduce((n, [, , , count]) => n + count, 0);

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ETL Anything — coverage</title>
<style>
  :root {
    color-scheme: dark;
    --bg: #07070c; --panel: #101018; --line: #23232f; --sunk: #0b0b12;
    --ink: #e8e9f0; --ink-muted: #9aa0b4; --ink-faint: #6a7086;
    --high: #39ff88; --mid: #00e5ff; --low: #ffb020; --bad: #ff2d55;
    --accent: #00e5ff;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--ink);
    font: 15px/1.55 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
  }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 40px 24px 80px; }
  header { border-bottom: 1px solid var(--line); padding-bottom: 24px; margin-bottom: 32px; }
  h1 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.01em; }
  h1 span { color: var(--accent); }
  .meta { color: var(--ink-faint); font-size: 13px; }
  h2 { margin: 0; font-size: 18px; }
  .sub { margin: 3px 0 0; color: var(--ink-muted); font-size: 13px; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 18px 0; }
  .tile {
    background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
    padding: 14px 16px; display: flex; flex-direction: column; gap: 2px;
  }
  .tlabel { font-size: 11px; text-transform: uppercase; letter-spacing: .09em; color: var(--ink-faint); }
  .tvalue { font-size: 26px; font-weight: 650; font-variant-numeric: tabular-nums; }
  .tvalue i { font-size: 14px; font-style: normal; opacity: .55; margin-left: 1px; }
  .tfrac { font-size: 12px; color: var(--ink-faint); font-variant-numeric: tabular-nums; }
  .headline .tile { background: linear-gradient(180deg, #12121c, #0d0d15); }
  .stack { margin-top: 44px; }
  .stack-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
  .drill { color: var(--accent); text-decoration: none; font-size: 13px; white-space: nowrap; }
  .drill:hover { text-decoration: underline; }
  .scroll { overflow-x: auto; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); }
  table { border-collapse: collapse; width: 100%; min-width: 860px; }
  th, td { text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--line); font-size: 13px; vertical-align: top; }
  thead th { color: var(--ink-faint); font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: .07em; background: var(--sunk); position: sticky; top: 0; }
  tbody tr:last-child td { border-bottom: 0; }
  td.file code { font-size: 12.5px; color: var(--ink); }
  .cap { display: block; color: var(--ink-faint); font-size: 11.5px; margin-top: 2px; max-width: 42ch; }
  .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .frac { display: block; font-size: 10.5px; color: var(--ink-faint); }
  .high { color: var(--high); } .mid { color: var(--mid); }
  .low { color: var(--low); } .bad { color: var(--bad); }
  .muted { color: var(--ink-faint); }
  .bar { width: 130px; }
  .track { display: block; height: 7px; border-radius: 4px; background: #1c1c28; overflow: hidden; }
  .fill { display: block; height: 100%; border-radius: 4px; }
  .fill.high { background: var(--high); } .fill.mid { background: var(--mid); }
  .fill.low { background: var(--low); } .fill.bad { background: var(--bad); }
  td.missing code { font-size: 11.5px; color: var(--ink-faint); }
  .note { margin-top: 44px; background: var(--panel); border: 1px solid var(--line); border-left: 3px solid var(--low); border-radius: 10px; padding: 18px 20px; }
  .note h3 { margin: 0 0 6px; font-size: 15px; }
  .note p { margin: 0 0 12px; color: var(--ink-muted); font-size: 13.5px; }
  .note table { min-width: 620px; }
  .note td, .note th { border-bottom: 1px solid var(--line); }
  footer { margin-top: 40px; color: var(--ink-faint); font-size: 12.5px; border-top: 1px solid var(--line); padding-top: 18px; }
  code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>ETL Anything — <span>coverage</span></h1>
    <p class="meta">Backend: pytest-cov (branch mode) · Frontend: vitest + v8 · Generated ${new Date().toISOString().replace("T", " ").slice(0, 16)} UTC</p>
  </header>

  <div class="tiles headline">
    ${statTile("Statements (all)", combined.statements)}
    ${statTile("Branches (all)", combined.branches)}
    ${statTile("Lines (all)", combined.lines)}
    ${statTile("Backend stmts", beTotals.statements)}
    ${statTile("Frontend stmts", feTotals.statements)}
  </div>

  ${stackSection(
    "Backend",
    "FastAPI workflow engine — <code>pytest --cov</code>, branch coverage enabled",
    beRows,
    "backend/htmlcov/index.html",
  )}

  ${stackSection(
    "Frontend",
    "Next.js canvas and route handlers — <code>vitest run --coverage</code> (v8)",
    feRows,
    "frontend/coverage/index.html",
  )}

  <div class="note">
    <h3>${xfailTotal} tests assert behaviour this code does not have yet</h3>
    <p>
      Known defects are covered by tests that assert the <em>correct</em> behaviour and are marked
      expected-to-fail (<code>pytest.mark.xfail(strict=True)</code> / <code>it.fails</code>). They keep the
      suite green today and flip to a loud failure the moment someone fixes the underlying bug — so a
      high percentage here means "exercised", not "correct".
    </p>
    <div class="scroll">
      <table>
        <thead><tr><th>Source</th><th>Defect</th><th>Spec</th><th class="num">Tests</th></tr></thead>
        <tbody>
          ${XFAILS.map(
            ([ref, desc, file, count]) =>
              `<tr><td><code>${escape(ref)}</code></td><td>${escape(desc)}</td><td><code>${escape(file)}</code></td><td class="num">${count}</td></tr>`,
          ).join("\n")}
        </tbody>
      </table>
    </div>
  </div>

  <footer>
    Playwright end-to-end specs (<code>frontend/tests/e2e/</code>) are <strong>not</strong> instrumented, so the
    behaviour they cover — drag-and-drop, handle connection, edge styling, and the run/poll/download
    lifecycle in <code>WorkflowCanvas.tsx</code> — does not appear in these numbers. That is the main
    reason <code>WorkflowCanvas.tsx</code> reads low.
    <br><br>
    Regenerate with <code>bash scripts/coverage.sh</code>.
  </footer>
</div>
</body>
</html>
`;

writeFileSync(OUT, html);

const line = (label, m) => `${label.padEnd(12)} ${pct(m.covered, m.total).toFixed(1).padStart(6)}%  (${m.covered}/${m.total})`;
console.log("\nMerged coverage report → " + relative(ROOT, OUT));
console.log(line("statements", combined.statements));
console.log(line("branches", combined.branches));
console.log(line("lines", combined.lines));
console.log(`\n  backend    ${pct(beTotals.statements.covered, beTotals.statements.total).toFixed(1)}% statements`);
console.log(`  frontend   ${pct(feTotals.statements.covered, feTotals.statements.total).toFixed(1)}% statements\n`);
