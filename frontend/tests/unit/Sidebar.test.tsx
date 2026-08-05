import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { fireEvent } from "@testing-library/react";

import { Sidebar } from "@/app/components/workflow/Sidebar";
import { getSidebarNodes } from "@/app/components/workflow/nodeConfig";

// The Garage is pure presentation over the registry — no provider, no state,
// no fetching — so it renders in jsdom as-is.

describe("Sidebar", () => {
  it("renders one draggable tile per sidebar node", () => {
    const { container } = render(<Sidebar />);

    const tiles = container.querySelectorAll('[draggable="true"]');
    expect(tiles).toHaveLength(getSidebarNodes().length);
  });

  it("shows every node's label and description", () => {
    render(<Sidebar />);

    for (const [, config] of getSidebarNodes()) {
      expect(screen.getByText(config.label)).toBeInTheDocument();
      expect(screen.getByText(config.description)).toBeInTheDocument();
    }
  });

  it("lists the parts in registry order", () => {
    render(<Sidebar />);

    const labels = getSidebarNodes().map(([, config]) => config.label);
    expect(labels).toEqual(["Cargo", "ECU Tune", "Chop Shop", "Finish Line", "Junction"]);
  });

  it("puts the node type on the drag payload under the key the canvas reads", () => {
    // WorkflowCanvas.onDrop reads exactly this MIME type; if either side
    // changes the string, drag-and-drop silently stops creating nodes.
    render(<Sidebar />);
    const setData = vi.fn();

    fireEvent.dragStart(screen.getByText("Cargo").closest('[draggable="true"]')!, {
      dataTransfer: { setData, effectAllowed: "none" },
    });

    expect(setData).toHaveBeenCalledWith("application/reactflow", "input");
  });

  it("sends the registry key, not the display label", () => {
    // "ECU Tune" is Fast & Furious flavour; "reasoning" is the contract.
    render(<Sidebar />);
    const setData = vi.fn();

    fireEvent.dragStart(screen.getByText("ECU Tune").closest('[draggable="true"]')!, {
      dataTransfer: { setData, effectAllowed: "none" },
    });

    expect(setData).toHaveBeenCalledWith("application/reactflow", "reasoning");
  });

  it("renders its Garage heading", () => {
    render(<Sidebar />);
    expect(screen.getByText("The Garage")).toBeInTheDocument();
  });
});
