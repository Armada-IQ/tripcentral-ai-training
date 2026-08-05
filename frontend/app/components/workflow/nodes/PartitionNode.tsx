import React, { useState } from "react";
import { Handle, Position, NodeProps, useReactFlow } from "reactflow";
import { Layers, Settings, Trash2 } from "lucide-react";
import { PartitionNodeData } from "../../types/workflow";

const MODEL_LABELS: Record<string, string> = {
  "claude-opus-5": "Claude Opus 5",
  "claude-sonnet-5": "Claude Sonnet 5",
  "claude-haiku-4-5": "Claude Haiku 4.5",
};

/** Mirrors MODELS_WITHOUT_TEMPERATURE in backend/node_handlers.py — these
 *  models reject the temperature param outright (400 "`temperature` is
 *  deprecated for this model"), so there is nothing to configure and showing
 *  the slider would imply otherwise. */
const MODELS_WITHOUT_TEMPERATURE = new Set(["claude-opus-5", "claude-sonnet-5"]);

const DEFAULT_MODEL = "claude-sonnet-5";
const DEFAULT_TEMPERATURE = 0.2;

export const PartitionNode: React.FC<NodeProps<PartitionNodeData>> = ({
  data,
  selected,
  id,
}) => {
  const { deleteElements, setNodes } = useReactFlow();
  const [showConfig, setShowConfig] = useState(false);

  const model = data.model ?? DEFAULT_MODEL;
  const temperature = data.temperature ?? DEFAULT_TEMPERATURE;
  const supportsTemperature = !MODELS_WITHOUT_TEMPERATURE.has(model);

  // Written through React Flow rather than assigned onto `data` in place, so
  // the canvas re-renders from its own state and nodeConfig's dataMapper reads
  // the same values the panel is showing.
  const updateData = (patch: Partial<PartitionNodeData>) => {
    setNodes((nodes) =>
      nodes.map((node) =>
        node.id === id ? { ...node, data: { ...node.data, ...patch } } : node
      )
    );
  };

  const handleDelete = () => {
    deleteElements({ nodes: [{ id }] });
  };

  return (
    <div
      className={`relative px-4 py-3 rounded-lg ui-panel bg-surface shadow-lg min-w-[250px] ${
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
          <Layers className="w-4 h-4 text-accent-ink" />
          <span className="font-display font-bold text-xs tracking-wider uppercase text-ink-strong">Chop Shop</span>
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
          <label className="text-xs font-medium text-ink">LLM Model:</label>
          <select
            className="w-full mt-1 text-xs border rounded px-2 py-1 nodrag"
            value={model}
            onChange={(e) =>
              updateData({ model: e.target.value as PartitionNodeData["model"] })
            }
            onMouseDown={(e) => e.stopPropagation()}
            onClick={(e) => e.stopPropagation()}
            onMouseUp={(e) => e.stopPropagation()}
          >
            <option value="claude-opus-5">Claude Opus 5</option>
            <option value="claude-sonnet-5">Claude Sonnet 5</option>
            <option value="claude-haiku-4-5">Claude Haiku 4.5</option>
          </select>

          {supportsTemperature && (
            <>
              <label className="text-xs font-medium text-ink mt-2 block">
                Temperature: {temperature.toFixed(2)}
              </label>
              <input
                type="range"
                min="0"
                max="1"
                step="0.1"
                value={temperature}
                onChange={(e) =>
                  updateData({ temperature: parseFloat(e.target.value) })
                }
                className="w-full mt-1 nodrag"
                onMouseDown={(e) => e.stopPropagation()}
              />
            </>
          )}

          <p className="text-xs text-ink-muted mt-2">
            Strips the upstream doc into parts, summarizing each with its page
            range and word count. Connect a Cargo node directly to this one.
          </p>
        </div>
      )}

      <div className="text-xs text-ink-muted mt-1">
        {MODEL_LABELS[model] ?? model} - Parts + word counts
      </div>

      <Handle
        type="source"
        position={Position.Right}
        className="w-3 h-3 bg-accent"
      />
    </div>
  );
};
