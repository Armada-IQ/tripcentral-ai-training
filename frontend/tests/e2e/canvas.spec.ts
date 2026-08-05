import { test, expect } from "@playwright/test";
import { dropNode, waitForCanvasReady } from "./helpers";

// Smoke coverage for the canvas shell. Anything that needs real geometry —
// dragging a node out of The Garage, connecting two handles, panning — lives
// here rather than in jsdom, because React Flow measures actual layout.

test("renders The Garage with every sidebar node", async ({ page }) => {
  await page.goto("/");

  const garage = page.locator("text=The Garage").locator("..");
  await expect(garage).toBeVisible();

  for (const label of ["Cargo", "ECU Tune", "Chop Shop", "Finish Line", "Junction"]) {
    await expect(garage.getByText(label, { exact: true })).toBeVisible();
  }
});

test("drags a node from the sidebar onto the canvas", async ({ page }) => {
  await page.goto("/");
  await waitForCanvasReady(page);

  await dropNode(page, "Cargo", { x: 420, y: 200 });

  await expect(page.locator(".react-flow__node")).toHaveCount(1);
});

test("refuses to run an empty workflow", async ({ page }) => {
  await page.goto("/");
  // Without this the click can land before hydration attaches the handler,
  // and runWorkflow never fires.
  await waitForCanvasReady(page);

  await page.getByRole("button", { name: /launch/i }).click();

  await expect(page.getByText(/empty grid/i)).toBeVisible();
});
