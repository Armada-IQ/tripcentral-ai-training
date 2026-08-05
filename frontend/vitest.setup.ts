import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// This file is the setup for *both* environments. The route-handler specs in
// tests/api/ run under `@vitest-environment node`, where none of the DOM
// globals below exist, so everything DOM-dependent is guarded rather than
// split into a second setup file.
const hasDom = typeof window !== "undefined";

// RTL auto-cleanup only fires when Vitest globals are enabled; we import
// explicitly instead, so unmount between tests by hand.
afterEach(() => {
  if (hasDom) cleanup();
});

// --- React Flow in jsdom -------------------------------------------------
// React Flow measures real geometry to place nodes, handles and edges. jsdom
// implements none of it, so a bare render throws. These shims are enough to
// render nodes and assert on their content; anything that depends on actual
// layout (dragging from the sidebar, connecting handles, panning/zooming)
// is not honestly testable here and belongs in tests/e2e/.

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= ResizeObserverStub as never;

class DOMMatrixReadOnlyStub {
  m22: number;
  constructor(transform?: string) {
    const scale = transform?.match(/matrix\(([^,]+)/);
    this.m22 = scale ? parseFloat(scale[1]) : 1;
  }
}
globalThis.DOMMatrixReadOnly ??= DOMMatrixReadOnlyStub as never;

if (hasDom) {
  Object.defineProperty(HTMLElement.prototype, "offsetHeight", {
    configurable: true,
    get() {
      return parseFloat(this.style.height) || 1;
    },
  });

  Object.defineProperty(HTMLElement.prototype, "offsetWidth", {
    configurable: true,
    get() {
      return parseFloat(this.style.width) || 1;
    },
  });

  (globalThis.SVGElement.prototype as unknown as { getBBox: () => object }).getBBox =
    () => ({ x: 0, y: 0, width: 0, height: 0 });
}
