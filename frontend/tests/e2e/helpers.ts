import { Page, expect } from "@playwright/test";

/**
 * Shared canvas helpers for the e2e specs.
 *
 * Everything here needs a real layout engine — dropping a node at a point,
 * dragging between two handles — which is exactly why these specs exist
 * alongside the jsdom ones rather than instead of them.
 */

/**
 * Wait until React has hydrated the canvas.
 *
 * Next.js serves server-rendered HTML first, so a click issued straight after
 * `goto()` can land on a button that has no handler attached yet and silently
 * do nothing. React stamps `__reactFiber$…` onto DOM nodes as it hydrates
 * them, which is a precise signal — unlike a fixed timeout.
 *
 * This also guarantees React Flow's `onInit` has run, so `reactFlowInstance`
 * is set and `onDrop` can convert screen coordinates to flow coordinates.
 */
export async function waitForCanvasReady(page: Page) {
  await page.locator(".react-flow__pane").waitFor({ state: "visible" });
  await page.waitForFunction(() => {
    const pane = document.querySelector(".react-flow__pane");
    return !!pane && Object.keys(pane).some((key) => key.startsWith("__reactFiber$"));
  });
}

/**
 * Drag a node type out of The Garage and drop it at a canvas position.
 *
 * The sidebar↔canvas handoff is HTML5 drag-and-drop (`dataTransfer`), not a
 * mouse drag, and Playwright's `dragTo` fails its actionability check here
 * because React Flow's full-bleed `<Background>` rect sits over the drop
 * point. Dispatching the drag events directly with a shared DataTransfer is
 * both deterministic and closer to what the browser actually does.
 */
export async function dropNode(
  page: Page,
  label: string,
  position: { x: number; y: number },
) {
  const tile = page.getByText(label, { exact: true }).first();
  const pane = page.locator(".react-flow__pane");
  const box = await pane.boundingBox();
  if (!box) throw new Error("Canvas pane has no layout");

  const dataTransfer = await page.evaluateHandle(() => new DataTransfer());
  const clientX = box.x + position.x;
  const clientY = box.y + position.y;

  await tile.dispatchEvent("dragstart", { dataTransfer });
  await pane.dispatchEvent("dragover", { dataTransfer, clientX, clientY });
  await pane.dispatchEvent("drop", { dataTransfer, clientX, clientY });
  await dataTransfer.dispose();
}

/**
 * Connect two nodes by dragging from one's source handle to the other's
 * target handle.
 *
 * React Flow only completes a connection on a real pointer sequence, so this
 * uses mouse.down/move/up rather than dragTo — and moves in two steps,
 * because a single jump can land outside the drop tolerance.
 */
export async function connect(
  page: Page,
  fromNodeIndex: number,
  toNodeIndex: number,
  sourceHandleId?: string,
) {
  const nodes = page.locator(".react-flow__node");
  const edges = page.locator(".react-flow__edge");
  const sourceSelector = sourceHandleId
    ? `.react-flow__handle.source[data-handleid="${sourceHandleId}"]`
    : ".react-flow__handle.source";

  const source = nodes.nth(fromNodeIndex).locator(sourceSelector).first();
  const target = nodes.nth(toNodeIndex).locator(".react-flow__handle.target").first();
  await source.scrollIntoViewIfNeeded();
  await target.scrollIntoViewIfNeeded();

  const before = await edges.count();

  // React Flow completes a connection based on what is under the pointer at
  // mouseup, which depends on the live transform. Re-measure and retry rather
  // than trusting one attempt: a single missed drop would otherwise surface
  // as a confusing edge-count assertion several lines later.
  await expect(async () => {
    const from = await source.boundingBox();
    const to = await target.boundingBox();
    if (!from || !to) throw new Error("Could not locate handles to connect");

    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.down();
    // Two hops: React Flow needs at least one intermediate move to start
    // tracking a connection before the pointer reaches the target.
    await page.mouse.move(
      (from.x + to.x) / 2 + from.width / 2,
      (from.y + to.y) / 2 + from.height / 2,
      { steps: 8 },
    );
    await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 8 });
    await page.mouse.up();

    await expect(edges).toHaveCount(before + 1, { timeout: 1500 });
  }).toPass({ timeout: 15_000 });
}

/** The canvas viewport's current zoom factor. */
async function currentZoom(page: Page): Promise<number> {
  const style = await page.locator(".react-flow__viewport").getAttribute("style");
  return parseFloat(style?.match(/scale\(([\d.]+)\)/)?.[1] ?? "1");
}

/**
 * Zoom the canvas out to roughly 1:1 before dropping any nodes.
 *
 * `<ReactFlow fitView>` fits on init — when the canvas is still empty — and
 * lands on the default maxZoom of 2. At 2x, a 340px gap between two drops is
 * only 170px in flow coordinates, which is narrower than a node, so nodes
 * overlap and cover each other's handles. Normalising first makes screen
 * distance and flow distance interchangeable.
 *
 * The zoom-out control divides by a fixed factor per click, so this converges
 * in a handful of iterations rather than relying on a magic count.
 */
export async function normalizeZoom(page: Page) {
  for (let attempt = 0; attempt < 10; attempt++) {
    if ((await currentZoom(page)) <= 1.05) return;
    await page.locator(".react-flow__controls-zoomout").click();
    await page.waitForTimeout(120);
  }
}

/** Re-frame the canvas around whatever is on it. */
export async function fitView(page: Page) {
  await page.locator(".react-flow__controls-fitview").click();
  // The transform is animated; let it land before measuring handles.
  await page.waitForTimeout(400);
}

/** Open a node's config panel via its Settings button. */
export async function openConfig(page: Page, nodeIndex: number) {
  await page.locator(".react-flow__node").nth(nodeIndex).locator("button").first().click();
}

/**
 * Stub every backend call the canvas makes, so a run can be driven end to end
 * without a FastAPI process or an Anthropic key.
 *
 * `statuses` is served one entry per poll, with the last one repeating — which
 * is how the progress bar gets something to animate over.
 */
export async function mockBackend(
  page: Page,
  {
    statuses,
    executionId = "exec-e2e",
    download = { body: "the final text", fileName: "summary.txt" },
    executeStatus = 200,
    executeBody,
  }: {
    statuses: Array<Record<string, unknown>>;
    executionId?: string;
    download?: { body: string; fileName: string };
    executeStatus?: number;
    executeBody?: Record<string, unknown>;
  },
) {
  const submitted: Array<Record<string, unknown>> = [];
  let poll = 0;

  await page.route("**/api/files", (route) =>
    route.fulfill({ json: { files: ["sample.pdf"] } }),
  );

  await page.route("**/api/workflows/execute", async (route) => {
    submitted.push(JSON.parse(route.request().postData() ?? "{}"));
    await route.fulfill({
      status: executeStatus,
      json: executeBody ?? {
        execution_id: executionId,
        status: "queued",
        message: "Workflow execution started",
      },
    });
  });

  await page.route("**/api/executions/*/status", async (route) => {
    const body = statuses[Math.min(poll, statuses.length - 1)];
    poll += 1;
    await route.fulfill({ json: body });
  });

  await page.route("**/api/executions/*/download", (route) =>
    route.fulfill({
      body: download.body,
      headers: {
        "content-type": "text/plain",
        "content-disposition": `attachment; filename="${download.fileName}"`,
      },
    }),
  );

  return {
    /** The workflow payloads POSTed to the execute route. */
    submitted,
    pollCount: () => poll,
  };
}

/** A status record in the shape the backend returns. */
export function statusRecord(
  status: string,
  completed: number,
  total = 3,
  extra: Record<string, unknown> = {},
) {
  return {
    execution_id: "exec-e2e",
    status,
    progress: { current_node: "llm_1", total_nodes: total, completed_nodes: completed },
    nodes: {},
    started_at: "now",
    ...extra,
  };
}

/**
 * Build the canonical Input → Reasoning → Output run on the canvas.
 *
 * X positions start past 340px: The Garage is `absolute left-4 w-64`, so it
 * covers the canvas out to ~272px and would swallow the drop.
 */
export async function buildLinearWorkflow(page: Page) {
  await waitForCanvasReady(page);
  await normalizeZoom(page);
  await dropNode(page, "Cargo", { x: 360, y: 120 });
  await dropNode(page, "ECU Tune", { x: 700, y: 300 });
  await dropNode(page, "Finish Line", { x: 1040, y: 480 });
  await expect(page.locator(".react-flow__node")).toHaveCount(3);

  await connect(page, 0, 1);
  await connect(page, 1, 2);
  await expect(page.locator(".react-flow__edge")).toHaveCount(2);
}
