import { test, expect } from "@playwright/test";
import {
  buildLinearWorkflow,
  connect,
  dropNode,
  normalizeZoom,
  mockBackend,
  openConfig,
  statusRecord,
  waitForCanvasReady,
} from "./helpers";

/**
 * The run lifecycle, driven through a real canvas against a mocked backend.
 *
 * These cannot live in jsdom: WorkflowCanvas seeds `useNodesState([])` with no
 * prop, so the only way to get a node onto the canvas is to drag one, and the
 * only way to get an edge is to drag between two handles — both of which need
 * a layout engine.
 *
 * Every backend call is intercepted with `page.route`, so no FastAPI process
 * runs and no Anthropic credit is spent.
 */

test.describe("connecting nodes", () => {
  test("wires Input → Reasoning → Output by dragging handles", async ({ page }) => {
    await mockBackend(page, { statuses: [statusRecord("queued", 0)] });
    await page.goto("/");

    await buildLinearWorkflow(page);

    await expect(page.locator(".react-flow__edge")).toHaveCount(2);
  });

  test("paints a rule node's true branch green and its false branch red", async ({ page }) => {
    // The stroke also drives the arrowhead colour, which is why it is a
    // literal in workflowPayload.ts rather than a CSS token. buildEdgeParams
    // is unit-tested; this is the half that proves it reaches the DOM.
    await mockBackend(page, { statuses: [statusRecord("queued", 0)] });
    await page.goto("/");
    await waitForCanvasReady(page);
    await normalizeZoom(page);

    await dropNode(page, "Junction", { x: 340, y: 300 });
    await dropNode(page, "Finish Line", { x: 800, y: 120 });
    await dropNode(page, "ECU Tune", { x: 800, y: 480 });
    await expect(page.locator(".react-flow__node")).toHaveCount(3);

    await connect(page, 0, 1, "true");
    await connect(page, 0, 2, "false");

    await expect(page.locator(".react-flow__edge")).toHaveCount(2);
    await expect(page.locator("path.react-flow__edge-path").first()).toHaveAttribute(
      "style",
      /stroke:\s*rgb\(57,\s*255,\s*136\)|stroke:\s*#39ff88/,
    );
    await expect(page.locator("path.react-flow__edge-path").nth(1)).toHaveAttribute(
      "style",
      /stroke:\s*rgb\(255,\s*45,\s*85\)|stroke:\s*#ff2d55/,
    );
    await expect(page.getByText("Green", { exact: true })).toBeVisible();
    await expect(page.getByText("Red", { exact: true })).toBeVisible();
  });

  test("removes a node and its edges via the trash button", async ({ page }) => {
    await mockBackend(page, { statuses: [statusRecord("queued", 0)] });
    await page.goto("/");
    await waitForCanvasReady(page);
    await normalizeZoom(page);

    await dropNode(page, "Cargo", { x: 360, y: 140 });
    await dropNode(page, "ECU Tune", { x: 760, y: 400 });
    await expect(page.locator(".react-flow__node")).toHaveCount(2);
    await connect(page, 0, 1);
    await expect(page.locator(".react-flow__edge")).toHaveCount(1);

    await page.locator(".react-flow__node").nth(1).getByTitle("Delete node").click();

    await expect(page.locator(".react-flow__node")).toHaveCount(1);
    await expect(page.locator(".react-flow__edge")).toHaveCount(0);
  });
});

test.describe("node configuration", () => {
  test("hides the Chop Shop temperature slider for a model that rejects it", async ({ page }) => {
    // PartitionNode writes through React Flow's store rather than mutating
    // `data` in place, so this round trip needs a node registered in a real
    // canvas — which is why it cannot be a jsdom spec.
    await mockBackend(page, { statuses: [statusRecord("queued", 0)] });
    await page.goto("/");
    await waitForCanvasReady(page);
    await normalizeZoom(page);

    await dropNode(page, "Chop Shop", { x: 420, y: 200 });
    await expect(page.locator(".react-flow__node")).toHaveCount(1);
    await openConfig(page, 0);

    const node = page.locator(".react-flow__node").first();
    // Default is Sonnet, which rejects `temperature`.
    await expect(node.locator('input[type="range"]')).toHaveCount(0);

    await node.locator("select").selectOption("claude-haiku-4-5");
    await expect(node.locator('input[type="range"]')).toHaveCount(1);
    await expect(node.getByText("Claude Haiku 4.5 - Parts + word counts")).toBeVisible();

    await node.locator("select").selectOption("claude-opus-5");
    await expect(node.locator('input[type="range"]')).toHaveCount(0);
    await expect(node.getByText("Claude Opus 5 - Parts + word counts")).toBeVisible();
  });
});

test.describe("submitting a workflow", () => {
  test("sends backend node types, not canvas node types", async ({ page }) => {
    const backend = await mockBackend(page, { statuses: [statusRecord("completed", 3)] });
    await page.goto("/");
    await buildLinearWorkflow(page);

    await page.getByRole("button", { name: /launch/i }).click();
    await expect(page.getByText("Crossed the line!", { exact: true })).toBeVisible();

    const { workflow } = backend.submitted[0] as {
      workflow: { nodes: Array<{ type: string }>; edges: unknown[] };
    };
    expect(workflow.nodes.map((node) => node.type)).toEqual(["input", "llm", "output"]);
    expect(workflow.edges).toHaveLength(2);
  });

  test("omits a Junction node from the payload", async ({ page }) => {
    // backendType is null for the Rule node until its handler exists, so it
    // renders on the canvas but is filtered out at submit time.
    const backend = await mockBackend(page, { statuses: [statusRecord("completed", 2)] });
    await page.goto("/");
    await waitForCanvasReady(page);
    await normalizeZoom(page);

    await dropNode(page, "Cargo", { x: 360, y: 140 });
    await dropNode(page, "Junction", { x: 760, y: 400 });
    await expect(page.locator(".react-flow__node")).toHaveCount(2);

    await page.getByRole("button", { name: /launch/i }).click();
    await expect(page.getByText("Crossed the line!", { exact: true })).toBeVisible();

    const { workflow } = backend.submitted[0] as { workflow: { nodes: Array<{ id: string }> } };
    expect(workflow.nodes).toHaveLength(1);
    expect(workflow.nodes[0].id).toMatch(/^input_/);
  });

  test("carries a configured prompt and model through to the payload", async ({ page }) => {
    const backend = await mockBackend(page, { statuses: [statusRecord("completed", 3)] });
    await page.goto("/");
    await buildLinearWorkflow(page);

    await openConfig(page, 1);
    await page.locator(".react-flow__node").nth(1).locator("textarea").fill("Extract every clause");
    await page
      .locator(".react-flow__node")
      .nth(1)
      .locator("select")
      .selectOption("claude-sonnet-5");

    await page.getByRole("button", { name: /launch/i }).click();
    await expect(page.getByText("Crossed the line!", { exact: true })).toBeVisible();

    const { workflow } = backend.submitted[0] as {
      workflow: { nodes: Array<{ type: string; data: Record<string, unknown> }> };
    };
    const llm = workflow.nodes.find((node) => node.type === "llm")!;
    expect(llm.data.prompt).toBe("Extract every clause");
    expect(llm.data.model).toBe("claude-sonnet-5");
  });
});

test.describe("polling and progress", () => {
  test("advances the progress bar and offers the payout on completion", async ({ page }) => {
    await mockBackend(page, {
      statuses: [
        statusRecord("processing", 1),
        statusRecord("processing", 2),
        statusRecord("completed", 3, 3, { completed_at: "later" }),
      ],
    });
    await page.goto("/");
    await buildLinearWorkflow(page);

    await page.getByRole("button", { name: /launch/i }).click();

    // Polling runs on a 1.5s interval, so the intermediate frames are real.
    await expect(page.getByText(/redlining\.\.\. 33%/i)).toBeVisible();
    await expect(page.getByText("Crossed the line!", { exact: true })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByRole("button", { name: /collect payout/i })).toBeVisible();
  });

  test("downloads the output with the backend's filename", async ({ page }) => {
    await mockBackend(page, {
      statuses: [statusRecord("completed", 3)],
      download: { body: "the final text", fileName: "heist-summary.txt" },
    });
    await page.goto("/");
    await buildLinearWorkflow(page);

    await page.getByRole("button", { name: /launch/i }).click();
    await page.getByRole("button", { name: /collect payout/i }).click();

    const download = await page.waitForEvent("download");
    expect(download.suggestedFilename()).toBe("heist-summary.txt");
  });

  test("reports a wrecked run with the backend's error", async ({ page }) => {
    await mockBackend(page, {
      statuses: [
        statusRecord("failed", 1, 3, { error: "Input file not found: nope.pdf" }),
      ],
    });
    await page.goto("/");
    await buildLinearWorkflow(page);

    await page.getByRole("button", { name: /launch/i }).click();

    await expect(page.getByText(/Input file not found: nope\.pdf/)).toBeVisible();
    await expect(page.getByRole("button", { name: /collect payout/i })).not.toBeVisible();
  });

  test("surfaces a rejected submission instead of polling forever", async ({ page }) => {
    await mockBackend(page, {
      statuses: [statusRecord("queued", 0)],
      executeStatus: 400,
      executeBody: { error: "Edge target 'rule_1' does not exist in nodes" },
    });
    await page.goto("/");
    await buildLinearWorkflow(page);

    await page.getByRole("button", { name: /launch/i }).click();

    await expect(page.getByText(/Edge target 'rule_1' does not exist/)).toBeVisible();
    await expect(page.getByRole("button", { name: /launch/i })).toBeEnabled();
  });
});
