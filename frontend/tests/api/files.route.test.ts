/**
 * @vitest-environment node
 *
 * /api/files is the one route that does not proxy to FastAPI — it reads and
 * writes the shared uploads directory on disk directly, which is how an
 * uploaded PDF becomes an Input node's `fileId`.
 *
 * `getUploadsDir()` is called per request rather than at module load, so
 * `vi.stubEnv` is enough to redirect it at a temp directory; no module
 * juggling required.
 */

import { mkdtemp, rm, writeFile, readdir } from "fs/promises";
import { tmpdir } from "os";
import { join } from "path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";

import { GET, POST } from "@/app/api/files/route";

let uploadsDir: string;

beforeEach(async () => {
  uploadsDir = await mkdtemp(join(tmpdir(), "etl-uploads-"));
  vi.stubEnv("UPLOADS_DIR", uploadsDir);
});

afterEach(async () => {
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
  await rm(uploadsDir, { recursive: true, force: true });
});

function uploadRequest(fileName: string, contents = "hello") {
  const formData = new FormData();
  formData.append("file", new File([contents], fileName));
  return new NextRequest("http://localhost:3000/api/files", {
    method: "POST",
    body: formData,
  });
}

describe("GET /api/files", () => {
  it("lists files in the uploads directory", async () => {
    await writeFile(join(uploadsDir, "a.pdf"), "x");
    await writeFile(join(uploadsDir, "b.txt"), "x");

    const response = await GET();

    expect(response.status).toBe(200);
    expect((await response.json()).files.sort()).toEqual(["a.pdf", "b.txt"]);
  });

  it("returns an empty list for an empty directory", async () => {
    const response = await GET();

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ files: [] });
  });

  it("creates the uploads directory when it does not exist yet", async () => {
    const missing = join(uploadsDir, "nested", "deeper");
    vi.stubEnv("UPLOADS_DIR", missing);

    const response = await GET();

    expect(response.status).toBe(200);
    await expect(readdir(missing)).resolves.toEqual([]);
  });

  it("filters out extensions the workflow engine cannot read", async () => {
    await writeFile(join(uploadsDir, "keep.pdf"), "x");
    await writeFile(join(uploadsDir, "drop.exe"), "x");
    await writeFile(join(uploadsDir, "drop.zip"), "x");

    const { files } = await (await GET()).json();

    expect(files).toEqual(["keep.pdf"]);
  });

  it("matches extensions case-insensitively", async () => {
    await writeFile(join(uploadsDir, "SHOUTING.PDF"), "x");

    const { files } = await (await GET()).json();

    expect(files).toEqual(["SHOUTING.PDF"]);
  });

  it("drops a file with no extension at all", async () => {
    // `lastIndexOf('.')` is -1 here, so `substring(-1)` yields the last
    // character — "E" — which is not in the allow-list. It filters out, but
    // by accident rather than by intent.
    await writeFile(join(uploadsDir, "README"), "x");

    const { files } = await (await GET()).json();

    expect(files).toEqual([]);
  });

  it("returns a 500 with an empty list when the directory cannot be read", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    // A path whose parent is a file cannot be created or listed.
    const notADirectory = join(uploadsDir, "a.pdf", "nope");
    await writeFile(join(uploadsDir, "a.pdf"), "x");
    vi.stubEnv("UPLOADS_DIR", notADirectory);

    const response = await GET();

    expect(response.status).toBe(500);
    expect(await response.json()).toEqual({
      error: "Failed to read uploads directory",
      files: [],
    });
  });
});

describe("POST /api/files", () => {
  it("stores an upload under a generated UUID name and reports both names", async () => {
    const response = await POST(uploadRequest("Q3 Contract.pdf", "file body"));

    expect(response.status).toBe(200);
    const body = await response.json();
    // The on-disk name is a UUID: the original name is never used as a path
    // segment, which is what keeps this route out of NOTES.md #3.
    expect(body.file_id).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.pdf$/,
    );
    expect(body.original_filename).toBe("Q3 Contract.pdf");
    expect(body.size).toBe("file body".length);
    expect(body.path).toBe(`/uploads/${body.file_id}`);
    await expect(readdir(uploadsDir)).resolves.toEqual([body.file_id]);
  });

  it("preserves the original extension on the stored name", async () => {
    const { file_id } = await (await POST(uploadRequest("notes.md"))).json();

    expect(file_id.endsWith(".md")).toBe(true);
  });

  it("rejects a request with no file", async () => {
    const request = new NextRequest("http://localhost:3000/api/files", {
      method: "POST",
      body: new FormData(),
    });

    const response = await POST(request);

    expect(response.status).toBe(400);
    expect(await response.json()).toEqual({ error: "No file provided" });
  });

  it("rejects an extension outside the allow-list", async () => {
    const response = await POST(uploadRequest("payload.exe"));

    expect(response.status).toBe(400);
    expect((await response.json()).error).toContain("File type not supported");
    await expect(readdir(uploadsDir)).resolves.toEqual([]);
  });

  it.each([".pdf", ".txt", ".md", ".csv", ".json"])(
    "accepts %s, which the UI advertises",
    async (extension) => {
      const response = await POST(uploadRequest(`sample${extension}`));

      expect(response.status).toBe(200);
    },
  );

  it("returns a 500 when the write fails", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    await writeFile(join(uploadsDir, "blocker"), "x");
    vi.stubEnv("UPLOADS_DIR", join(uploadsDir, "blocker", "nested"));

    const response = await POST(uploadRequest("doc.pdf"));

    expect(response.status).toBe(500);
    expect((await response.json()).error).toBe("Failed to upload file");
  });
});

describe("upload/list contract", () => {
  it("lists a file straight after it is uploaded", async () => {
    // The round trip an Input node depends on: upload, then pick from the
    // dropdown that GET populates.
    const { file_id } = await (await POST(uploadRequest("contract.pdf"))).json();

    const { files } = await (await GET()).json();

    expect(files).toContain(file_id);
  });
});
