import { describe, it, expect } from "vitest";
import { MarkerType, type Connection, type Edge, type Node } from "reactflow";

import {
  buildEdge,
  buildEdgeParams,
  buildWorkflowDefinition,
} from "@/app/components/workflow/workflowPayload";

const node = (id: string, type: string, data: Record<string, unknown> = {}): Node => ({
  id,
  type,
  position: { x: 10, y: 20 },
  data,
});

const edge = (id: string, source: string, target: string): Edge => ({ id, source, target });

const connection = (overrides: Partial<Connection> = {}): Connection => ({
  source: "rule_1",
  target: "output_1",
  sourceHandle: null,
  targetHandle: null,
  ...overrides,
});

// ===========================================================================
// buildWorkflowDefinition — what actually gets POSTed
// ===========================================================================

describe("buildWorkflowDefinition", () => {
  it("renames each React Flow type to its backend type", () => {
    const payload = buildWorkflowDefinition(
      [
        node("input_1", "input", { fileId: "abc.pdf", fileName: "abc.pdf" }),
        node("reasoning_1", "reasoning", { prompt: "Summarize", model: "claude-sonnet-5" }),
        node("output_1", "output", { fileName: "out.json", format: "json" }),
      ],
      [],
    );

    // "reasoning" is the canvas name; "llm" is the contract with FastAPI.
    expect(payload.nodes.map((n) => n.type)).toEqual(["input", "llm", "output"]);
  });

  it("keeps each node's id and position", () => {
    const payload = buildWorkflowDefinition([node("input_1", "input")], []);

    expect(payload.nodes[0].id).toBe("input_1");
    expect(payload.nodes[0].position).toEqual({ x: 10, y: 20 });
  });

  it("runs each node's data through its dataMapper", () => {
    const payload = buildWorkflowDefinition(
      [
        node("reasoning_1", "reasoning", {
          prompt: "Summarize",
          model: "claude-sonnet-5",
          temperature: 0.3,
          // React-only fields the backend has no model field for.
          label: "reasoning node",
        }),
      ],
      [],
    );

    expect(payload.nodes[0].data).toEqual({
      prompt: "Summarize",
      model: "claude-sonnet-5",
      temperature: 0.3,
    });
  });

  it("fills in defaults for an untouched node", () => {
    const payload = buildWorkflowDefinition(
      [node("reasoning_1", "reasoning", { label: "reasoning node" })],
      [],
    );

    expect(payload.nodes[0].data).toEqual({
      prompt: "",
      model: "claude-haiku-4-5",
      temperature: 0.7,
    });
  });

  it("preserves a deliberate temperature of 0", () => {
    // `?? 0.7` rather than `|| 0.7` — a user asking for deterministic output
    // must not have it silently upgraded here.
    const payload = buildWorkflowDefinition(
      [node("partition_1", "partition", { model: "claude-haiku-4-5", temperature: 0 })],
      [],
    );

    expect(payload.nodes[0].data.temperature).toBe(0);
  });

  it("drops nodes the backend has no handler for", () => {
    // The Rule node has backendType: null — implementing its handler is a
    // Tier 2 workshop exercise, so it is filtered out of every submission.
    const payload = buildWorkflowDefinition(
      [node("input_1", "input"), node("rule_1", "rule"), node("output_1", "output")],
      [],
    );

    expect(payload.nodes.map((n) => n.id)).toEqual(["input_1", "output_1"]);
  });

  it("drops a node type that is not in the registry at all", () => {
    const payload = buildWorkflowDefinition(
      [node("input_1", "input"), node("nitrous_1", "nitrous")],
      [],
    );

    expect(payload.nodes.map((n) => n.id)).toEqual(["input_1"]);
  });

  it("flattens edges to id/source/target only", () => {
    const styled: Edge = {
      ...edge("e1", "input_1", "output_1"),
      sourceHandle: "true",
      animated: true,
      label: "Green",
      style: { stroke: "#39ff88" },
    };

    const payload = buildWorkflowDefinition([], [styled]);

    expect(payload.edges).toEqual([{ id: "e1", source: "input_1", target: "output_1" }]);
  });

  it("returns empty collections for an empty canvas", () => {
    expect(buildWorkflowDefinition([], [])).toEqual({ nodes: [], edges: [] });
  });

  it("produces a payload the backend accepts for the canonical run", () => {
    const payload = buildWorkflowDefinition(
      [
        node("input_1", "input", { fileId: "abc.pdf", fileName: "abc.pdf" }),
        node("reasoning_1", "reasoning", { prompt: "Summarize" }),
        node("output_1", "output", {}),
      ],
      [edge("e1", "input_1", "reasoning_1"), edge("e2", "reasoning_1", "output_1")],
    );

    expect(payload).toEqual({
      nodes: [
        {
          id: "input_1",
          type: "input",
          position: { x: 10, y: 20 },
          data: { fileId: "abc.pdf", fileName: "abc.pdf" },
        },
        {
          id: "reasoning_1",
          type: "llm",
          position: { x: 10, y: 20 },
          data: { prompt: "Summarize", model: "claude-haiku-4-5", temperature: 0.7 },
        },
        {
          id: "output_1",
          type: "output",
          position: { x: 10, y: 20 },
          data: { fileName: "output.json", format: "json" },
        },
      ],
      edges: [
        { id: "e1", source: "input_1", target: "reasoning_1" },
        { id: "e2", source: "reasoning_1", target: "output_1" },
      ],
    });
  });

  it.fails(
    "should not emit edges pointing at a node it dropped (NOTES.md #9, [assignment])",
    () => {
      // Nodes are filtered but edges are not, so any canvas with a *wired*
      // Rule node submits an edge referencing a node that isn't in the
      // payload, and the backend rejects the whole graph with a 400
      // ("Edge target 'rule_1' does not exist in nodes").
      //
      // Filtering these edges is part of the Rule node exercise in
      // FEATURES.md, so this documents the gap rather than closing it.
      const payload = buildWorkflowDefinition(
        [node("input_1", "input"), node("rule_1", "rule")],
        [edge("e1", "input_1", "rule_1")],
      );

      const ids = new Set(payload.nodes.map((n) => n.id));
      expect(payload.edges.every((e) => ids.has(e.source) && ids.has(e.target))).toBe(true);
    },
  );
});

// ===========================================================================
// buildEdgeParams / buildEdge — how a new connection is styled
// ===========================================================================

describe("buildEdgeParams", () => {
  it("styles an ordinary connection cyan with no label", () => {
    const params = buildEdgeParams(node("input_1", "input"), connection());

    expect(params).toEqual({
      label: "",
      className: "wf-edge",
      style: { stroke: "#00e5ff", strokeWidth: 2 },
    });
  });

  it("styles a rule node's true branch green", () => {
    const params = buildEdgeParams(node("rule_1", "rule"), connection({ sourceHandle: "true" }));

    expect(params).toEqual({
      label: "Green",
      className: "wf-edge wf-edge--true",
      style: { stroke: "#39ff88", strokeWidth: 2 },
    });
  });

  it("styles a rule node's false branch red", () => {
    const params = buildEdgeParams(node("rule_1", "rule"), connection({ sourceHandle: "false" }));

    expect(params).toEqual({
      label: "Red",
      className: "wf-edge wf-edge--false",
      style: { stroke: "#ff2d55", strokeWidth: 2 },
    });
  });

  it("ignores handle names on a non-rule node", () => {
    // Only the Rule node has named handles; a "true" handle elsewhere would
    // be a bug, and must not silently produce a Green branch.
    const params = buildEdgeParams(node("input_1", "input"), connection({ sourceHandle: "true" }));

    expect(params.label).toBe("");
    expect(params.style.stroke).toBe("#00e5ff");
  });

  it("falls back to the default for an unrecognised rule handle", () => {
    const params = buildEdgeParams(node("rule_1", "rule"), connection({ sourceHandle: "maybe" }));

    expect(params.label).toBe("");
    expect(params.style.stroke).toBe("#00e5ff");
  });

  it("falls back to the default when the source node cannot be found", () => {
    const params = buildEdgeParams(undefined, connection({ sourceHandle: "true" }));

    expect(params.style.stroke).toBe("#00e5ff");
  });
});

describe("buildEdge", () => {
  it("colours the arrowhead to match the stroke", () => {
    // The marker is an SVG fill painted by React Flow, so it cannot inherit
    // the stroke — the two have to be derived together or they drift.
    const built = buildEdge(node("rule_1", "rule"), connection({ sourceHandle: "false" }));

    expect(built.style.stroke).toBe("#ff2d55");
    expect(built.markerEnd).toEqual({ type: MarkerType.ArrowClosed, color: "#ff2d55" });
  });

  it("omits the label key entirely for an unlabelled edge", () => {
    // An empty-string label would render an empty pill on the canvas.
    const built = buildEdge(node("input_1", "input"), connection());

    expect("label" in built).toBe(false);
  });

  it("carries the connection's handles through to React Flow", () => {
    const built = buildEdge(
      node("rule_1", "rule"),
      connection({ sourceHandle: "true", targetHandle: "in" }),
    );

    expect(built.source).toBe("rule_1");
    expect(built.target).toBe("output_1");
    expect(built.sourceHandle).toBe("true");
    expect(built.targetHandle).toBe("in");
    expect(built.type).toBe("smoothstep");
    expect(built.animated).toBe(true);
  });
});
