import React from "react";
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ReactFlowProvider } from "reactflow";
import { OutputNode } from "@/app/components/workflow/nodes/OutputNode";
import type { OutputNodeData } from "@/app/components/types/workflow";

// Node components call useReactFlow() and render <Handle>, both of which read
// React Flow's store — so they need the provider even when rendered alone.
function renderNode(data: OutputNodeData = {}) {
  return render(
    <ReactFlowProvider>
      <OutputNode
        id="output-1"
        type="output"
        data={data}
        selected={false}
        zIndex={0}
        isConnectable
        xPos={0}
        yPos={0}
        dragging={false}
      />
    </ReactFlowProvider>
  );
}

describe("OutputNode", () => {
  it("renders its Finish Line title", () => {
    renderNode();
    expect(screen.getByText("Finish Line")).toBeInTheDocument();
  });

  it("defaults an unconfigured node to output.json", () => {
    renderNode();
    expect(screen.getByText("🏁 output.json")).toBeInTheDocument();
  });

  it("shows the configured filename", () => {
    renderNode({ fileName: "heist-summary.md", format: "md" });
    expect(screen.getByText("🏁 heist-summary.md")).toBeInTheDocument();
  });

  it("keeps the config panel closed until the settings button is clicked", async () => {
    const user = userEvent.setup();
    renderNode();

    expect(screen.queryByLabelText(/output format/i)).not.toBeInTheDocument();

    await user.click(screen.getAllByRole("button")[0]);

    expect(screen.getByText("Output Format:")).toBeInTheDocument();
    expect(screen.getByText("Output Filename:")).toBeInTheDocument();
  });

  it("marks the node as selected with an outline rather than a border", () => {
    // .ui-panel sets `border` outright and sits outside @layer, so a Tailwind
    // border-* utility would be dead here — selection has to use outline.
    const { container } = render(
      <ReactFlowProvider>
        <OutputNode
          id="output-1"
          type="output"
          data={{}}
          selected
          zIndex={0}
          isConnectable
          xPos={0}
          yPos={0}
          dragging={false}
        />
      </ReactFlowProvider>
    );

    expect(container.querySelector(".outline-accent")).not.toBeNull();
  });
});
