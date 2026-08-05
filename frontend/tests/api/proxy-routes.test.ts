/**
 * @vitest-environment node
 *
 * The three thin proxies between the browser and FastAPI: execute, status and
 * download. The browser never talks to :8000 directly, so these routes are the
 * only place a backend error gets translated into something the UI can show.
 *
 * `FASTAPI_URL` is read at module scope in all three, so each spec stubs the
 * env var and then imports the route dynamically, with `vi.resetModules()`
 * between tests so the constant is re-evaluated.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";

const BACKEND = "http://backend.test:8000";

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  vi.resetModules();
  vi.stubEnv("FASTAPI_URL", BACKEND);
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  // These routes log every backend error; keep the test output readable.
  vi.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** A `params` argument in the Next 15 shape — a Promise, not a plain object. */
const routeContext = (id: string) => ({ params: Promise.resolve({ id }) });

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });

// ===========================================================================
// POST /api/workflows/execute
// ===========================================================================

describe("POST /api/workflows/execute", () => {
  const validWorkflow = { nodes: [{ id: "input_1" }], edges: [] };

  async function post(body: unknown) {
    const { POST } = await import("@/app/api/workflows/execute/route");
    return POST(
      new NextRequest("http://localhost:3000/api/workflows/execute", {
        method: "POST",
        body: JSON.stringify(body),
        headers: { "content-type": "application/json" },
      }),
    );
  }

  it("forwards a valid workflow to the backend and returns the execution id", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ execution_id: "exec-123", status: "queued", message: "Workflow execution started" }),
    );

    const response = await post({ workflow: validWorkflow });

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({
      execution_id: "exec-123",
      status: "queued",
      message: "Workflow execution started",
    });
    expect(fetchMock).toHaveBeenCalledWith(`${BACKEND}/api/workflows/execute`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ workflow: validWorkflow }),
    });
  });

  it("returns only the three fields the UI needs", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ execution_id: "exec-123", status: "queued", internal_debug: "leak me" }),
    );

    const body = await (await post({ workflow: validWorkflow })).json();

    expect(Object.keys(body).sort()).toEqual(["execution_id", "message", "status"]);
  });

  it("supplies a default message when the backend omits one", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ execution_id: "exec-123", status: "queued" }));

    const body = await (await post({ workflow: validWorkflow })).json();

    expect(body.message).toBe("Workflow execution started");
  });

  it.each([
    [{}, "Workflow definition is required"],
    [{ workflow: { edges: [] } }, "Workflow must contain a nodes array"],
    [{ workflow: { nodes: "not an array", edges: [] } }, "Workflow must contain a nodes array"],
    [{ workflow: { nodes: [] } }, "Workflow must contain an edges array"],
  ])("rejects a malformed body without calling the backend (%#)", async (body, expected) => {
    const response = await post(body);

    expect(response.status).toBe(400);
    expect((await response.json()).error).toBe(expected);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("passes the backend's status code and detail through", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ detail: "Edge target 'rule_1' does not exist in nodes" }, 400),
    );

    const response = await post({ workflow: validWorkflow });

    expect(response.status).toBe(400);
    expect((await response.json()).error).toBe("Edge target 'rule_1' does not exist in nodes");
  });

  it("survives a non-JSON error body from the backend", async () => {
    // A 502 from a proxy in front of FastAPI returns HTML, not JSON.
    fetchMock.mockResolvedValue(new Response("<html>Bad Gateway</html>", { status: 502 }));

    const response = await post({ workflow: validWorkflow });

    expect(response.status).toBe(502);
    expect((await response.json()).error).toBe("<html>Bad Gateway</html>");
  });

  it("returns a 500 when the backend is unreachable", async () => {
    fetchMock.mockRejectedValue(new Error("ECONNREFUSED"));

    const response = await post({ workflow: validWorkflow });

    expect(response.status).toBe(500);
    expect(await response.json()).toEqual({
      error: "Failed to execute workflow",
      details: "ECONNREFUSED",
    });
  });
});

// ===========================================================================
// GET /api/executions/[id]/status
// ===========================================================================

describe("GET /api/executions/[id]/status", () => {
  async function get(id: string) {
    const { GET } = await import("@/app/api/executions/[id]/status/route");
    return GET(
      new NextRequest(`http://localhost:3000/api/executions/${id}/status`),
      routeContext(id),
    );
  }

  it("passes the backend's status record through untouched", async () => {
    const record = {
      execution_id: "exec-123",
      status: "processing",
      progress: { current_node: "llm_1", total_nodes: 3, completed_nodes: 1 },
      nodes: { input_1: { status: "completed" } },
    };
    fetchMock.mockResolvedValue(jsonResponse(record));

    const response = await get("exec-123");

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(record);
    expect(fetchMock).toHaveBeenCalledWith(`${BACKEND}/api/executions/exec-123/status`);
  });

  it("rejects an empty execution id without calling the backend", async () => {
    const response = await get("");

    expect(response.status).toBe(400);
    expect((await response.json()).error).toBe("Execution ID is required");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards a 404 for an unknown execution", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: "Execution not found" }, 404));

    const response = await get("nope");

    expect(response.status).toBe(404);
    expect((await response.json()).error).toBe("Execution not found");
  });

  it("returns a 500 when the backend is unreachable", async () => {
    fetchMock.mockRejectedValue(new Error("ECONNREFUSED"));

    const response = await get("exec-123");

    expect(response.status).toBe(500);
    expect((await response.json()).error).toBe("Failed to poll execution status");
  });

  it("turns a non-JSON error body into a 500 rather than the backend's status", async () => {
    // `response.json()` on the error path is unguarded here, unlike the
    // download route, which wraps it in its own try/catch. A backend error
    // that isn't JSON therefore surfaces as a generic 500 and the real status
    // code is lost — the UI shows "Failed to poll execution status" instead of
    // "Execution not found".
    fetchMock.mockResolvedValue(new Response("<html>Bad Gateway</html>", { status: 502 }));

    const response = await get("exec-123");

    expect(response.status).toBe(500);
    expect((await response.json()).error).toBe("Failed to poll execution status");
  });
});

// ===========================================================================
// GET /api/executions/[id]/download
// ===========================================================================

describe("GET /api/executions/[id]/download", () => {
  async function get(id: string) {
    const { GET } = await import("@/app/api/executions/[id]/download/route");
    return GET(
      new NextRequest(`http://localhost:3000/api/executions/${id}/download`),
      routeContext(id),
    );
  }

  it("streams the file back with the backend's content type and filename", async () => {
    fetchMock.mockResolvedValue(
      new Response("the report body", {
        status: 200,
        headers: {
          "content-type": "text/plain",
          "content-disposition": 'attachment; filename="summary.txt"',
        },
      }),
    );

    const response = await get("exec-123");

    expect(response.status).toBe(200);
    expect(await response.text()).toBe("the report body");
    expect(response.headers.get("content-type")).toBe("text/plain");
    expect(response.headers.get("content-disposition")).toBe('attachment; filename="summary.txt"');
  });

  it("preserves binary payloads byte for byte", async () => {
    const bytes = new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x00, 0xff]);
    fetchMock.mockResolvedValue(
      new Response(bytes, { status: 200, headers: { "content-type": "application/pdf" } }),
    );

    const response = await get("exec-123");

    expect(new Uint8Array(await response.arrayBuffer())).toEqual(bytes);
  });

  it("synthesizes a filename when the backend sends no content-disposition", async () => {
    fetchMock.mockResolvedValue(new Response("body", { status: 200 }));

    const response = await get("exec-123");

    expect(response.headers.get("content-disposition")).toBe(
      'attachment; filename="output-exec-123.txt"',
    );
  });

  it("falls back to octet-stream when the backend sends no content type", async () => {
    // `new Response(string)` sets text/plain, so an explicitly empty header
    // is what exercises the fallback.
    fetchMock.mockResolvedValue(new Response(new Uint8Array([1, 2, 3]), { status: 200 }));

    const response = await get("exec-123");

    expect(response.headers.get("content-type")).toBe("application/octet-stream");
  });

  it("leaves an ordinary quoted filename untouched", async () => {
    // The cleanup regex only matches a doubled-quote form, so the normal
    // header must pass through unchanged.
    fetchMock.mockResolvedValue(
      new Response("body", {
        status: 200,
        headers: { "content-disposition": 'attachment; filename="Q3 Report.pdf"' },
      }),
    );

    const response = await get("exec-123");

    expect(response.headers.get("content-disposition")).toBe(
      'attachment; filename="Q3 Report.pdf"',
    );
  });

  it("rejects an empty execution id without calling the backend", async () => {
    const response = await get("");

    expect(response.status).toBe(400);
    expect((await response.json()).error).toBe("Execution ID is required");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards the backend's detail for a run that has not finished", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ detail: "Execution not completed yet. Current status: processing" }, 400),
    );

    const response = await get("exec-123");

    expect(response.status).toBe(400);
    expect((await response.json()).error).toBe(
      "Execution not completed yet. Current status: processing",
    );
  });

  it("keeps the backend's status code when the error body is not JSON", async () => {
    fetchMock.mockResolvedValue(new Response("<html>Bad Gateway</html>", { status: 502 }));

    const response = await get("exec-123");

    expect(response.status).toBe(502);
    expect((await response.json()).error).toBe("Failed to download output file");
  });

  it("returns a 500 when the backend is unreachable", async () => {
    fetchMock.mockRejectedValue(new Error("ECONNREFUSED"));

    const response = await get("exec-123");

    expect(response.status).toBe(500);
    expect((await response.json()).error).toBe("Failed to download file");
  });
});
