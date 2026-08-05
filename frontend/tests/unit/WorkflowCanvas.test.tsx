import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import WorkflowCanvas from "@/app/components/workflow/WorkflowCanvas";

/**
 * What is honestly testable here, and what is not.
 *
 * WorkflowCanvas seeds `useNodesState([])` with no prop, so the only way to
 * put a node on the canvas is to drag one — which needs real geometry jsdom
 * does not have. That means the run/poll/progress/download lifecycle, edge
 * styling and node deletion all live in tests/e2e/run.spec.ts instead.
 *
 * What is left, and covered here: the shell, and the empty-canvas guard —
 * which is the one branch of runWorkflow that returns before any fetch.
 */

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ files: [] }) });
  vi.stubGlobal("fetch", fetchMock);
  vi.spyOn(console, "log").mockImplementation(() => {});
  vi.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("WorkflowCanvas shell", () => {
  it("renders the wordmark and the garage palette", () => {
    render(<WorkflowCanvas />);

    expect(screen.getByText("The Garage")).toBeInTheDocument();
    expect(screen.getByText("Cargo")).toBeInTheDocument();
  });

  it("starts on an editable default run name", async () => {
    const user = userEvent.setup();
    render(<WorkflowCanvas />);

    const nameField = screen.getByDisplayValue("Untitled Run");
    await user.clear(nameField);
    await user.type(nameField, "Heist Run");

    expect(screen.getByDisplayValue("Heist Run")).toBeInTheDocument();
  });

  it("hides the status bar while idle", () => {
    render(<WorkflowCanvas />);

    expect(screen.queryByText(/staging/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/redlining/i)).not.toBeInTheDocument();
  });

  it("offers no payout button before a run has completed", () => {
    render(<WorkflowCanvas />);

    expect(screen.queryByRole("button", { name: /collect payout/i })).not.toBeInTheDocument();
  });

  it("shows a Launch button that is enabled at rest", () => {
    render(<WorkflowCanvas />);

    expect(screen.getByRole("button", { name: /launch/i })).toBeEnabled();
  });
});

describe("runWorkflow on an empty canvas", () => {
  it("refuses to submit and says why", async () => {
    const user = userEvent.setup();
    render(<WorkflowCanvas />);

    await user.click(screen.getByRole("button", { name: /launch/i }));

    expect(await screen.findByText(/empty grid/i)).toBeInTheDocument();
  });

  it("never reaches the execute endpoint", async () => {
    const user = userEvent.setup();
    render(<WorkflowCanvas />);

    await user.click(screen.getByRole("button", { name: /launch/i }));

    await waitFor(() => expect(screen.getByText(/empty grid/i)).toBeInTheDocument());
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/api/workflows/execute")),
    ).toBe(false);
  });

  it("re-enables the Launch button so the user can try again", async () => {
    // The button is disabled optimistically before validation runs; leaving it
    // that way would strand the user on a canvas they cannot submit.
    const user = userEvent.setup();
    render(<WorkflowCanvas />);

    await user.click(screen.getByRole("button", { name: /launch/i }));

    await waitFor(() => expect(screen.getByText(/empty grid/i)).toBeInTheDocument());
    expect(screen.getByRole("button", { name: /launch/i })).toBeEnabled();
  });
});
