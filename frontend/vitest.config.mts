import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Resolves the "@/*" alias from tsconfig.json.
  resolve: { tsconfigPaths: true },
  // WorkflowCanvas imports reactflow's stylesheet, which makes Vite look for a
  // PostCSS config and choke on the Tailwind 4 plugin. An empty inline config
  // stops the lookup; `test.css: false` below means no CSS is processed anyway.
  css: { postcss: { plugins: [] } },
  test: {
    // jsdom is the default because most specs render components. The route
    // handler specs in tests/api/ opt out with a `@vitest-environment node`
    // docblock — they need NextRequest/NextResponse and fs/promises, neither
    // of which behaves under jsdom.
    environment: "jsdom",
    setupFiles: ["./vitest.setup.ts"],
    // Unit/component/route tests — tests/e2e/ belongs to Playwright.
    include: ["tests/{unit,api}/**/*.test.{ts,tsx}"],
    css: false,
    coverage: {
      provider: "v8",
      include: ["app/**/*.{ts,tsx}"],
      // layout/page are the Next.js shell — no logic, and rendering them
      // would pull in the font loader for nothing.
      exclude: ["app/layout.tsx", "app/page.tsx"],
      // `json-summary` is what scripts/build-coverage-report.mjs reads to
      // merge these numbers with the backend's.
      reporter: ["text", "html", "json-summary"],
      reportsDirectory: "coverage",
    },
  },
});
