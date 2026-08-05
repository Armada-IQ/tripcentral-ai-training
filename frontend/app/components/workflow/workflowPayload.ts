/**
 * Pure translation between React Flow's canvas state and the shapes the rest
 * of the app expects — the submitted workflow payload, and a new edge's
 * styling.
 *
 * Both of these used to live inline in WorkflowCanvas.tsx. They are the only
 * logic in that component that is decidable without a browser: everything else
 * needs real geometry (drag, connect, pan) and is covered by tests/e2e/.
 * Extracting them is what lets the frontend↔backend contract be asserted in a
 * unit test rather than only in a browser.
 */

import { MarkerType, Connection, Edge, Node } from "reactflow";
import { NODE_CONFIGS } from "./nodeConfig";

/** A node as the FastAPI service expects it. */
export interface BackendNode {
  id: string;
  type: string;
  position: { x: number; y: number };
  data: Record<string, unknown>;
}

/** An edge as the FastAPI service expects it — no handles, no styling. */
export interface BackendEdge {
  id: string;
  source: string;
  target: string;
}

export interface WorkflowPayload {
  nodes: BackendNode[];
  edges: BackendEdge[];
}

/**
 * Translate canvas state into the payload POSTed to /api/workflows/execute.
 *
 * Two things happen here that the backend depends on:
 *
 * - The React Flow type is swapped for the registry's `backendType`, so a
 *   "reasoning" node is submitted as "llm".
 * - Nodes whose `backendType` is null — currently just the Rule node, whose
 *   handler is a workshop exercise — are dropped from the payload.
 *
 * Note that edges are mapped unconditionally, so an edge attached to a dropped
 * node is still submitted and the backend rejects the graph with a 400
 * (NOTES.md #9). That is deliberate: filtering those edges is part of the Rule
 * node assignment, and this function must keep behaving exactly as it did
 * inline in WorkflowCanvas until that exercise lands.
 */
export function buildWorkflowDefinition(
  nodes: Node[],
  edges: Edge[]
): WorkflowPayload {
  return {
    nodes: nodes
      .map((node) => {
        const nodeType = node.type as string;
        const config = NODE_CONFIGS[nodeType];

        // Skip nodes without config or without backend support
        if (!config || !config.backendType) {
          return null;
        }

        return {
          id: node.id,
          type: config.backendType,
          position: node.position,
          data: config.dataMapper(node.data),
        };
      })
      .filter((node): node is NonNullable<typeof node> => node !== null),
    edges: edges.map((edge) => ({
      id: edge.id,
      source: edge.source,
      target: edge.target,
    })),
  };
}

/** The styling half of a new edge, before it is handed to `addEdge`. */
export interface EdgeParams {
  label: string;
  className: string;
  style: { stroke: string; strokeWidth: number };
}

/**
 * Decide a new edge's label, class and stroke from where it was dragged from.
 *
 * Only a Rule node's two named handles ("true" / "false") get special
 * treatment; everything else is the default cyan. The stroke stays a literal
 * rather than a token because it also drives the arrowhead colour, which is an
 * SVG fill no CSS variable can reach — see globals.css.
 */
export function buildEdgeParams(
  sourceNode: Node | undefined,
  params: Connection
): EdgeParams {
  const isRuleNode = sourceNode?.type === "rule";

  let edgeLabel = "";
  let edgeClass = "wf-edge";
  let edgeStyle = { stroke: "#00e5ff", strokeWidth: 2 };

  if (isRuleNode && params.sourceHandle) {
    if (params.sourceHandle === "true") {
      edgeLabel = "Green";
      edgeClass = "wf-edge wf-edge--true";
      edgeStyle = { stroke: "#39ff88", strokeWidth: 2 };
    } else if (params.sourceHandle === "false") {
      edgeLabel = "Red";
      edgeClass = "wf-edge wf-edge--false";
      edgeStyle = { stroke: "#ff2d55", strokeWidth: 2 };
    }
  }

  return { label: edgeLabel, className: edgeClass, style: edgeStyle };
}

/**
 * The full edge object handed to React Flow's `addEdge`.
 *
 * Kept next to `buildEdgeParams` so the marker colour can never drift from the
 * stroke colour it is derived from.
 */
export function buildEdge(sourceNode: Node | undefined, params: Connection) {
  const { label, className, style } = buildEdgeParams(sourceNode, params);

  return {
    ...params,
    type: "smoothstep",
    animated: true,
    className,
    style,
    markerEnd: {
      type: MarkerType.ArrowClosed,
      color: style.stroke,
    },
    ...(label && { label }),
  };
}
