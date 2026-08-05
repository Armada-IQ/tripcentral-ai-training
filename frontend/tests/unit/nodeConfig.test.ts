import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import {
  NODE_CONFIGS,
  getNodeConfig,
  getSidebarNodes,
  isBackendSupported,
} from "@/app/components/workflow/nodeConfig";

describe("NODE_CONFIGS registry", () => {
  it("keys the registry by each config's own frontendType", () => {
    for (const [key, config] of Object.entries(NODE_CONFIGS)) {
      expect(config.frontendType).toBe(key);
    }
  });

  it("gives every node a minimap colour as a literal hex value", () => {
    // The minimap paints dots via an SVG fill callback, so these cannot be
    // CSS tokens — see nodeConfig.ts.
    for (const config of Object.values(NODE_CONFIGS)) {
      expect(config.color).toMatch(/^#[0-9a-f]{6}$/i);
    }
  });

  it("looks configs up by frontend type and returns undefined for unknown ones", () => {
    expect(getNodeConfig("reasoning")).toBe(NODE_CONFIGS.reasoning);
    expect(getNodeConfig("nitrous")).toBeUndefined();
  });

  it("lists every sidebar-visible node in The Garage", () => {
    const labels = getSidebarNodes().map(([, config]) => config.label);
    expect(labels).toEqual([
      "Cargo",
      "ECU Tune",
      "Chop Shop",
      "Finish Line",
      "Junction",
    ]);
  });

  it("reports the Rule node as unsupported by the backend", () => {
    // Junction renders on the canvas but has no backend handler; WorkflowCanvas
    // filters it out at submit time. Implementing it is a workshop exercise —
    // when it lands, this expectation flips to true.
    expect(isBackendSupported("rule")).toBe(false);
    expect(isBackendSupported("input")).toBe(true);
    expect(isBackendSupported("nitrous")).toBe(false);
  });
});

describe("dataMapper", () => {
  it("maps a configured Input node to the backend payload", () => {
    expect(NODE_CONFIGS.input.dataMapper({ fileId: "abc.pdf", fileName: "brief.pdf" })).toEqual({
      fileId: "abc.pdf",
      fileName: "brief.pdf",
    });
  });

  it("falls back to empty strings for an unconfigured Input node", () => {
    expect(NODE_CONFIGS.input.dataMapper({})).toEqual({ fileId: "", fileName: "" });
  });

  it("defaults an unconfigured Reasoning node to Haiku at 0.7", () => {
    expect(NODE_CONFIGS.reasoning.dataMapper({})).toEqual({
      prompt: "",
      model: "claude-haiku-4-5",
      temperature: 0.7,
    });
  });

  it("preserves temperature 0 rather than treating it as unset", () => {
    // `??` not `||` — 0 is a legitimate temperature and must survive.
    expect(NODE_CONFIGS.reasoning.dataMapper({ temperature: 0 })).toMatchObject({
      temperature: 0,
    });
    expect(NODE_CONFIGS.partition.dataMapper({ temperature: 0 })).toMatchObject({
      temperature: 0,
    });
  });

  it("defaults an unconfigured Partition node to Sonnet at 0.2", () => {
    expect(NODE_CONFIGS.partition.dataMapper({})).toEqual({
      model: "claude-sonnet-5",
      temperature: 0.2,
    });
  });

  it("defaults an unconfigured Output node to output.json", () => {
    expect(NODE_CONFIGS.output.dataMapper({})).toEqual({
      fileName: "output.json",
      format: "json",
    });
  });

  it("drops React-only fields that the backend does not model", () => {
    const mapped = NODE_CONFIGS.reasoning.dataMapper({
      prompt: "Summarise it",
      label: "some canvas label",
      sourceType: "upload",
    });
    expect(mapped).not.toHaveProperty("label");
    expect(mapped).not.toHaveProperty("sourceType");
  });
});

describe("frontend↔backend node type contract", () => {
  // The two registries are synced by hand (see CLAUDE.md). This reads the
  // backend's NODE_HANDLERS directly so drift fails a test instead of failing
  // a workflow run with a 400.
  const backendTypes = (() => {
    const source = readFileSync(
      resolve(__dirname, "../../../backend/main.py"),
      "utf8"
    );
    const block = source.match(/NODE_HANDLERS\s*=\s*\{([^}]*)\}/);
    if (!block) throw new Error("Could not find NODE_HANDLERS in backend/main.py");
    return [...block[1].matchAll(/["']([^"']+)["']\s*:/g)].map((m) => m[1]);
  })();

  it("finds the backend handler registry", () => {
    expect(backendTypes.length).toBeGreaterThan(0);
  });

  it("only sends backendTypes the backend has a handler for", () => {
    const sent = Object.values(NODE_CONFIGS)
      .map((config) => config.backendType)
      .filter((type): type is string => type !== null);

    for (const type of sent) {
      expect(backendTypes, `backend has no handler for "${type}"`).toContain(type);
    }
  });

  it("keeps the backend's Pydantic data models in step with its handlers", () => {
    // NODE_DATA_MODELS decides which model `data` is parsed with; a handler
    // without a matching entry means the node validates by shape alone and
    // fails mid-run instead of at the edge with a 422.
    const source = readFileSync(resolve(__dirname, "../../../backend/main.py"), "utf8");
    const block = source.match(/NODE_DATA_MODELS[^=]*=\s*\{([^}]*)\}/);
    if (!block) throw new Error("Could not find NODE_DATA_MODELS in backend/main.py");
    const modelled = [...block[1].matchAll(/["']([^"']+)["']\s*:/g)].map((m) => m[1]);

    expect(modelled.sort()).toEqual([...backendTypes].sort());
  });
});
