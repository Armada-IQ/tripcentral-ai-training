import React, { useState } from "react";
import { Handle, Position, NodeProps, useReactFlow } from "reactflow";
import { Download, Settings, Trash2 } from "lucide-react";
import { OutputNodeData } from "../../types/workflow";

export const OutputNode: React.FC<NodeProps<OutputNodeData>> = ({
  data,
  selected,
  id,
}) => {
  const { deleteElements } = useReactFlow();
  const [showConfig, setShowConfig] = useState(false);

  const handleDelete = () => {
    deleteElements({ nodes: [{ id }] });
  };

  // Initialize data fields if not set
  if (!data.format) data.format = "json";
  if (!data.fileName) data.fileName = "output.json";

  return (
    <div
      className={`relative px-4 py-3 rounded-lg ui-panel bg-surface shadow-lg min-w-[200px] ${
        selected ? "outline outline-2 outline-accent" : ""
      }`}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="w-3 h-3 bg-accent"
      />

      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <Download className="w-4 h-4 text-accent-ink" />
          <span className="font-display font-bold text-xs tracking-wider uppercase text-ink-strong">
            Finish Line
          </span>
        </div>
        <div className="flex items-center gap-1">
          <button
            onClick={() => setShowConfig(!showConfig)}
            className="text-ink-muted hover:text-ink"
          >
            <Settings className="w-4 h-4" />
          </button>
          <button
            onClick={handleDelete}
            className="text-ink-faint hover:text-danger transition-colors"
            title="Delete node"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {showConfig && (
        <div
          className="mt-2 p-2 rounded-md bg-sunk ui-inset nodrag"
          onMouseDown={(e) => e.stopPropagation()}
          onClick={(e) => e.stopPropagation()}
        >
          <label className="text-xs font-medium text-ink">
            Output Format:
          </label>
          <select
            className="w-full mt-1 text-xs border rounded px-2 py-1 nodrag"
            value={data.format}
            onChange={(e) => {
              data.format = e.target.value as OutputNodeData["format"];
              // Auto-update extension when format changes
              const baseName =
                data.fileName?.replace(/\.(txt|json|md)$/, "") || "output";
              data.fileName = `${baseName}.${e.target.value}`;
            }}
            onMouseDown={(e) => e.stopPropagation()}
          >
            <option value="json">JSON</option>
            <option value="txt">Text</option>
            <option value="md">Markdown</option>
          </select>

          <label className="text-xs font-medium text-ink mt-2 block">
            Output Filename:
          </label>
          <input
            type="text"
            className="w-full mt-1 text-xs border rounded px-2 py-1 nodrag"
            placeholder="output.json"
            value={data.fileName}
            onChange={(e) => {
              data.fileName = e.target.value;
            }}
            onMouseDown={(e) => e.stopPropagation()}
          />
        </div>
      )}

      <div className="text-xs text-ink-muted mt-1">
        {data.fileName
          ? `🏁 ${data.fileName}`
          : data.label || "Name the payout"}
      </div>
    </div>
  );
};
