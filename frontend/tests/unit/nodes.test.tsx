import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ReactFlowProvider } from "reactflow";

import { InputNode } from "@/app/components/workflow/nodes/InputNode";
import { OutputNode } from "@/app/components/workflow/nodes/OutputNode";
import { ReasoningNode } from "@/app/components/workflow/nodes/ReasoningNode";
import { PartitionNode } from "@/app/components/workflow/nodes/PartitionNode";
import { RuleNode } from "@/app/components/workflow/nodes/RuleNode";
import { nodeTypes } from "@/app/components/workflow/nodes";
import { NODE_CONFIGS } from "@/app/components/workflow/nodeConfig";

/**
 * Node components call useReactFlow() and render <Handle>, both of which read
 * React Flow's store — so they need the provider even when rendered alone.
 *
 * Note what these specs deliberately do *not* cover: writes that go through
 * `setNodes` (PartitionNode) need a mounted <ReactFlow> with the node actually
 * registered in the store, not just a provider. Those, plus drag, connect and
 * pan, live in tests/e2e/.
 */
function renderNode(
  Component: React.ComponentType<never>,
  data: Record<string, unknown> = {},
  props: Record<string, unknown> = {},
) {
  const Node = Component as React.ComponentType<Record<string, unknown>>;
  return render(
    <ReactFlowProvider>
      <Node
        id="node-1"
        type="test"
        data={data}
        selected={false}
        zIndex={0}
        isConnectable
        xPos={0}
        yPos={0}
        dragging={false}
        {...props}
      />
    </ReactFlowProvider>,
  );
}

/** Every node's first button is its Settings toggle. */
const openConfig = async (user: ReturnType<typeof userEvent.setup>) =>
  user.click(screen.getAllByRole("button")[0]);

// ===========================================================================
// Registry drift
// ===========================================================================

describe("node registry", () => {
  it("has a React component for every configured node type", () => {
    // Mirrors the backend drift guard in nodeConfig.test.ts: adding a node to
    // NODE_CONFIGS without registering its component makes React Flow render
    // nothing at all, with no error.
    expect(Object.keys(nodeTypes).sort()).toEqual(Object.keys(NODE_CONFIGS).sort());
  });
});

// ===========================================================================
// InputNode — "Cargo"
// ===========================================================================

describe("InputNode", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    // fetchFiles() runs on mount whenever sourceType is "upload", so every
    // render of this node hits the network.
    fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ files: ["a1b2.pdf", "c3d4.txt"] }),
    });
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("renders its Cargo title", async () => {
    renderNode(InputNode);
    expect(screen.getByText("Cargo")).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  });

  it("prompts for cargo when nothing is selected", async () => {
    renderNode(InputNode);
    expect(screen.getByText("Pick up cargo")).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  });

  it("shows the chosen filename once one is set", async () => {
    renderNode(InputNode, { fileName: "contract.pdf" });
    expect(screen.getByText("📦 contract.pdf")).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  });

  it("fetches the uploads listing on mount", async () => {
    renderNode(InputNode);

    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/files"));
  });

  it("offers every uploaded file in the picker", async () => {
    const user = userEvent.setup();
    renderNode(InputNode);
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());

    await openConfig(user);

    expect(await screen.findByRole("option", { name: "a1b2.pdf" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "c3d4.txt" })).toBeInTheDocument();
  });

  it("says so when the uploads folder is empty", async () => {
    fetchMock.mockResolvedValue({ ok: true, json: async () => ({ files: [] }) });
    const user = userEvent.setup();
    renderNode(InputNode);
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());

    await openConfig(user);

    expect(await screen.findByText("No files in uploads folder")).toBeInTheDocument();
  });

  it("survives a failed listing without crashing the node", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    fetchMock.mockRejectedValue(new Error("offline"));
    const user = userEvent.setup();
    renderNode(InputNode);

    await openConfig(user);

    expect(await screen.findByText("No files in uploads folder")).toBeInTheDocument();
  });

  it("accepts exactly the extensions the upload route allows", async () => {
    const user = userEvent.setup();
    const { container } = renderNode(InputNode);
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());

    await openConfig(user);

    const fileInput = container.querySelector('input[type="file"]');
    expect(fileInput).toHaveAttribute("accept", ".pdf,.txt,.md,.csv,.json");
  });

  it("swaps the upload picker for a path field on a remote source", async () => {
    const user = userEvent.setup();
    renderNode(InputNode);
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    await openConfig(user);

    // Two comboboxes are open here — source type first, file picker second.
    await user.selectOptions(screen.getAllByRole("combobox")[0], "s3");

    expect(screen.getByPlaceholderText("Path/URL")).toBeInTheDocument();
    expect(screen.queryByText("Upload File:")).not.toBeInTheDocument();
  });

  it("uploads a chosen file and shows its original name", async () => {
    fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({ file_id: "uuid-1.pdf", original_filename: "Q3.pdf" }),
        };
      }
      return { ok: true, json: async () => ({ files: [] }) };
    });
    const user = userEvent.setup();
    const { container } = renderNode(InputNode);
    await openConfig(user);

    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    await user.upload(fileInput, new File(["body"], "Q3.pdf", { type: "application/pdf" }));

    expect(await screen.findByText("📦 Q3.pdf")).toBeInTheDocument();
  });

  it("alerts rather than failing silently when an upload is rejected", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const alertMock = vi.fn();
    vi.stubGlobal("alert", alertMock);
    fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        return { ok: false, json: async () => ({ error: "Failed to upload file" }) };
      }
      return { ok: true, json: async () => ({ files: [] }) };
    });
    const user = userEvent.setup();
    const { container } = renderNode(InputNode);
    await openConfig(user);

    // Must be an allowed extension: user-event honours the `accept`
    // attribute, so a .exe would never fire a change event at all — the
    // rejection being tested here is the server's, not the browser's.
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    await user.upload(fileInput, new File(["body"], "doc.pdf", { type: "application/pdf" }));

    await waitFor(() =>
      expect(alertMock).toHaveBeenCalledWith("Upload failed: Failed to upload file"),
    );
  });
});

// ===========================================================================
// ReasoningNode — "ECU Tune"
// ===========================================================================

describe("ReasoningNode", () => {
  it("renders its ECU Tune title", () => {
    renderNode(ReasoningNode);
    expect(screen.getByText("ECU Tune")).toBeInTheDocument();
  });

  it("defaults to Haiku and asks for a prompt", () => {
    renderNode(ReasoningNode);
    expect(screen.getByText("Claude Haiku 4.5 - Write the tune")).toBeInTheDocument();
  });

  it("reports a tuned node once a prompt is set", () => {
    renderNode(ReasoningNode, { prompt: "Summarize this", model: "claude-sonnet-5" });
    expect(screen.getByText("Claude Sonnet 5 - Tuned")).toBeInTheDocument();
  });

  it("keeps the config panel closed until asked", async () => {
    const user = userEvent.setup();
    renderNode(ReasoningNode);

    expect(screen.queryByPlaceholderText("Enter your prompt here...")).not.toBeInTheDocument();
    await openConfig(user);
    expect(screen.getByPlaceholderText("Enter your prompt here...")).toBeInTheDocument();
  });

  it("offers the models the backend's model_map knows", async () => {
    const user = userEvent.setup();
    renderNode(ReasoningNode);
    await openConfig(user);

    const options = screen.getAllByRole("option").map((option) => option.getAttribute("value"));
    expect(options).toEqual(["claude-haiku-4-5", "claude-sonnet-5"]);
  });

  it("writes a typed prompt onto the node data", async () => {
    const user = userEvent.setup();
    const data: Record<string, unknown> = {};
    renderNode(ReasoningNode, data);
    await openConfig(user);

    await user.type(screen.getByPlaceholderText("Enter your prompt here..."), "Extract clauses");

    expect(data.prompt).toBe("Extract clauses");
  });

  it("shows the temperature to two decimal places", async () => {
    const user = userEvent.setup();
    renderNode(ReasoningNode, { temperature: 0.3 });
    await openConfig(user);

    expect(screen.getByText("Temperature: 0.30")).toBeInTheDocument();
  });

  it("respects a stored temperature of 0", async () => {
    const user = userEvent.setup();
    renderNode(ReasoningNode, { temperature: 0 });
    await openConfig(user);

    expect(screen.getByText("Temperature: 0.00")).toBeInTheDocument();
  });
});

// ===========================================================================
// PartitionNode — "Chop Shop"
// ===========================================================================

describe("PartitionNode", () => {
  it("renders its Chop Shop title", () => {
    renderNode(PartitionNode);
    expect(screen.getByText("Chop Shop")).toBeInTheDocument();
  });

  it("defaults to Sonnet", () => {
    renderNode(PartitionNode);
    expect(screen.getByText("Claude Sonnet 5 - Parts + word counts")).toBeInTheDocument();
  });

  it("offers all three partition models", async () => {
    const user = userEvent.setup();
    renderNode(PartitionNode);
    await openConfig(user);

    const options = screen.getAllByRole("option").map((option) => option.getAttribute("value"));
    expect(options).toEqual(["claude-opus-5", "claude-sonnet-5", "claude-haiku-4-5"]);
  });

  it.each(["claude-sonnet-5", "claude-opus-5"])(
    "hides the temperature slider for %s, which rejects the param",
    async (model) => {
      // Mirrors MODELS_WITHOUT_TEMPERATURE in backend/node_handlers.py. These
      // models 400 on `temperature`, so offering the control would imply a
      // setting that cannot be sent.
      const user = userEvent.setup();
      const { container } = renderNode(PartitionNode, { model });
      await openConfig(user);

      expect(container.querySelector('input[type="range"]')).toBeNull();
      expect(screen.queryByText(/^Temperature:/)).not.toBeInTheDocument();
    },
  );

  it("shows the temperature slider for haiku, which accepts the param", async () => {
    const user = userEvent.setup();
    const { container } = renderNode(PartitionNode, { model: "claude-haiku-4-5" });
    await openConfig(user);

    expect(container.querySelector('input[type="range"]')).not.toBeNull();
    expect(screen.getByText("Temperature: 0.20")).toBeInTheDocument();
  });

  it("explains that it must be wired straight to a Cargo node", async () => {
    // The handler rejects any input without per-page spans, which only the
    // Input node emits — so this hint is load-bearing, not decoration.
    const user = userEvent.setup();
    renderNode(PartitionNode);
    await openConfig(user);

    expect(screen.getByText(/Connect a Cargo node directly to this one/)).toBeInTheDocument();
  });
});

// ===========================================================================
// RuleNode — "Junction"
// ===========================================================================

describe("RuleNode", () => {
  it("renders its Junction title", () => {
    renderNode(RuleNode);
    expect(screen.getByText("Junction")).toBeInTheDocument();
  });

  it("prompts for a split while no condition has a variable", () => {
    renderNode(RuleNode);
    expect(screen.getByText("Set the split")).toBeInTheDocument();
  });

  it("summarises a single configured condition", () => {
    renderNode(RuleNode, {
      conditions: [{ variable: "total", operator: ">", value: "100" }],
    });

    expect(screen.getByText("1 condition (AND)")).toBeInTheDocument();
  });

  it("pluralises and names the logic for several conditions", () => {
    renderNode(RuleNode, {
      conditions: [
        { variable: "total", operator: ">", value: "100" },
        { variable: "region", operator: "==", value: "EU" },
      ],
      logic: "OR",
    });

    expect(screen.getByText("2 conditions (OR)")).toBeInTheDocument();
  });

  it("counts only conditions that name a variable", () => {
    renderNode(RuleNode, {
      conditions: [
        { variable: "total", operator: ">", value: "100" },
        { variable: "", operator: "==", value: "" },
      ],
    });

    expect(screen.getByText("1 condition (AND)")).toBeInTheDocument();
  });

  it("adds a condition row on demand", async () => {
    const user = userEvent.setup();
    renderNode(RuleNode);
    await openConfig(user);
    expect(screen.getAllByPlaceholderText("value1")).toHaveLength(1);

    await user.click(screen.getByText(/add condition/i));

    expect(screen.getAllByPlaceholderText("value1")).toHaveLength(2);
  });

  it("refuses to remove the last remaining condition", async () => {
    const user = userEvent.setup();
    const { container } = renderNode(RuleNode);
    await openConfig(user);

    const removeButtons = Array.from(container.querySelectorAll("button")).filter(
      (button) => (button as HTMLButtonElement).disabled,
    );
    expect(removeButtons.length).toBeGreaterThan(0);
  });

  it("removes a condition once there is more than one", async () => {
    const user = userEvent.setup();
    renderNode(RuleNode, {
      conditions: [
        { variable: "a", operator: "==", value: "1" },
        { variable: "b", operator: "==", value: "2" },
      ],
    });
    await openConfig(user);
    expect(screen.getAllByPlaceholderText("value1")).toHaveLength(2);

    await user.click(screen.getByDisplayValue("a").parentElement!.querySelector("button")!);

    expect(screen.getAllByPlaceholderText("value1")).toHaveLength(1);
  });

  it("writes a typed variable back onto the node data", async () => {
    const user = userEvent.setup();
    const data: Record<string, unknown> = {};
    renderNode(RuleNode, data);
    await openConfig(user);

    await user.type(screen.getAllByPlaceholderText("value1")[0], "total");

    expect((data.conditions as Array<{ variable: string }>)[0].variable).toBe("total");
  });

  it("labels its two output lanes in the config panel", async () => {
    // The lane legend explains which handle is which; the handles themselves
    // carry the ids "true"/"false" that WorkflowCanvas.onConnect branches on.
    const user = userEvent.setup();
    renderNode(RuleNode);
    await openConfig(user);

    expect(screen.getByText("Lanes")).toBeInTheDocument();
    expect(screen.getByText("Green")).toBeInTheDocument();
    expect(screen.getByText("Red")).toBeInTheDocument();
  });

  it("exposes true and false source handles for the canvas to style edges from", () => {
    const { container } = renderNode(RuleNode);

    expect(container.querySelector('[data-handleid="true"]')).not.toBeNull();
    expect(container.querySelector('[data-handleid="false"]')).not.toBeNull();
  });
});

// ===========================================================================
// Config-panel writes
//
// Three of the five nodes assign onto `data` in place; PartitionNode is the
// only one that writes through React Flow's store, which needs a mounted
// <ReactFlow> rather than just a provider.
// ===========================================================================

describe("OutputNode config", () => {
  it("rewrites the filename extension when the format changes", async () => {
    const user = userEvent.setup();
    const data: Record<string, unknown> = { fileName: "summary.json", format: "json" };
    renderNode(OutputNode, data);
    await openConfig(user);

    await user.selectOptions(screen.getAllByRole("combobox")[0], "md");

    expect(data.format).toBe("md");
    expect(data.fileName).toBe("summary.md");
  });

  it("falls back to a default base name when there is nothing to rename", async () => {
    const user = userEvent.setup();
    const data: Record<string, unknown> = {};
    renderNode(OutputNode, data);
    await openConfig(user);
    // The component defaults fileName to output.json during render.
    await user.selectOptions(screen.getAllByRole("combobox")[0], "txt");

    expect(data.fileName).toBe("output.txt");
  });

  it("records a typed filename", async () => {
    const user = userEvent.setup();
    const data: Record<string, unknown> = { fileName: "", format: "json" };
    renderNode(OutputNode, data);
    await openConfig(user);

    // fireEvent rather than user.type: the input's value is bound to `data`
    // with no state behind it, so React never re-renders and typing appends
    // to the stale value instead of replacing it.
    fireEvent.change(screen.getByDisplayValue("output.json"), {
      target: { value: "heist.json" },
    });

    expect(data.fileName).toBe("heist.json");
  });

  it("does not re-render the footer when the format rewrites the filename", async () => {
    // `data` is mutated in place with no setState, so the summary line keeps
    // showing the old name until something else re-renders the node. Pinned
    // because the value the backend receives and the value on screen differ.
    const user = userEvent.setup();
    const data: Record<string, unknown> = { fileName: "summary.json", format: "json" };
    renderNode(OutputNode, data);
    await openConfig(user);

    await user.selectOptions(screen.getAllByRole("combobox")[0], "md");

    expect(data.fileName).toBe("summary.md");
    expect(screen.getByText("🏁 summary.json")).toBeInTheDocument();
  });
});

describe("ReasoningNode config", () => {
  it("records a model change on the node data", async () => {
    const user = userEvent.setup();
    const data: Record<string, unknown> = {};
    renderNode(ReasoningNode, data);
    await openConfig(user);

    await user.selectOptions(screen.getByRole("combobox"), "claude-sonnet-5");

    expect(data.model).toBe("claude-sonnet-5");
    expect(screen.getByText("Claude Sonnet 5 - Write the tune")).toBeInTheDocument();
  });

  it("records a temperature change on the node data", async () => {
    const data: Record<string, unknown> = {};
    const user = userEvent.setup();
    const { container } = renderNode(ReasoningNode, data);
    await openConfig(user);

    const slider = container.querySelector('input[type="range"]') as HTMLInputElement;
    fireEvent.change(slider, { target: { value: "0.9" } });

    expect(data.temperature).toBe(0.9);
    expect(screen.getByText("Temperature: 0.90")).toBeInTheDocument();
  });
});

// PartitionNode's write path goes through `setNodes`, which only works when the
// node is registered in a mounted React Flow store — and React Flow will not
// render nodes without real container measurement, which jsdom has no way to
// provide. That behaviour is covered in tests/e2e/run.spec.ts instead.
