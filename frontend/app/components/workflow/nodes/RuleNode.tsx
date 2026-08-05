import React, { useState } from "react";
import { Handle, Position, NodeProps, useReactFlow } from "reactflow";
import { GitBranch, Settings, X, Trash2 } from "lucide-react";
import { RuleNodeData, RuleCondition } from "../../types/workflow";

export const RuleNode: React.FC<NodeProps<RuleNodeData>> = ({
  data,
  selected,
  id,
}) => {
  const { deleteElements } = useReactFlow();
  const [showConfig, setShowConfig] = useState(false);
  const [conditions, setConditions] = useState<RuleCondition[]>(
    data.conditions || [{ variable: "", operator: "==", value: "" }]
  );
  const [logic, setLogic] = useState<"AND" | "OR">(data.logic || "AND");

  const handleDelete = () => {
    deleteElements({ nodes: [{ id }] });
  };

  const updateConditions = (newConditions: RuleCondition[]) => {
    setConditions(newConditions);
    data.conditions = newConditions;
  };

  const updateLogic = (newLogic: "AND" | "OR") => {
    setLogic(newLogic);
    data.logic = newLogic;
  };

  const handleConditionChange = (
    index: number,
    field: keyof RuleCondition,
    value: string
  ) => {
    const newConditions = [...conditions];
    newConditions[index] = { ...newConditions[index], [field]: value };
    updateConditions(newConditions);
  };

  const addCondition = () => {
    updateConditions([
      ...conditions,
      { variable: "", operator: "==", value: "" },
    ]);
  };

  const removeCondition = (index: number) => {
    if (conditions.length > 1) {
      const newConditions = conditions.filter((_, i) => i !== index);
      updateConditions(newConditions);
    }
  };

  const getRuleDisplay = () => {
    if (conditions.length === 0 || !conditions[0].variable) {
      return "Set the split";
    }
    const count = conditions.filter((c) => c.variable).length;
    return `${count} condition${count !== 1 ? "s" : ""} (${logic})`;
  };

  const operatorOptions = [
    { value: "==", label: "is equal to" },
    { value: "!=", label: "is not equal to" },
    { value: ">", label: "is greater than" },
    { value: "<", label: "is less than" },
    { value: ">=", label: "is greater than or equal to" },
    { value: "<=", label: "is less than or equal to" },
    { value: "is", label: "is" },
    { value: "is not", label: "is not" },
    { value: "in", label: "contains" },
    { value: "not in", label: "does not contain" },
  ];

  return (
    <div
      className={`relative px-4 py-3 rounded-lg ui-panel bg-surface shadow-lg min-w-[300px] ${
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
          <GitBranch className="w-4 h-4 text-accent-ink" />
          <span className="font-display font-bold text-xs tracking-wider uppercase text-ink-strong">
            Junction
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
          className="mt-2 p-3 rounded-md bg-sunk ui-inset nodrag"
          onMouseDown={(e) => e.stopPropagation()}
          onClick={(e) => e.stopPropagation()}
        >
          <div className="mb-2">
            <label className="text-xs font-semibold text-ink">
              Conditions
            </label>
          </div>

          {conditions.map((condition, index) => (
            <div key={index}>
              <div className="flex items-center gap-2 mb-2">
                <input
                  type="text"
                  className="flex-1 text-xs border rounded px-2 py-1.5 nodrag"
                  placeholder="value1"
                  value={condition.variable}
                  onChange={(e) =>
                    handleConditionChange(index, "variable", e.target.value)
                  }
                  onMouseDown={(e) => e.stopPropagation()}
                />
                <select
                  className="flex-1 text-xs border rounded px-2 py-1.5 nodrag bg-surface"
                  value={condition.operator}
                  onChange={(e) =>
                    handleConditionChange(index, "operator", e.target.value)
                  }
                  onMouseDown={(e) => e.stopPropagation()}
                >
                  {operatorOptions.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  className="flex-1 text-xs border rounded px-2 py-1.5 nodrag"
                  placeholder="value2"
                  value={condition.value}
                  onChange={(e) =>
                    handleConditionChange(index, "value", e.target.value)
                  }
                  onMouseDown={(e) => e.stopPropagation()}
                />
                <button
                  onClick={() => removeCondition(index)}
                  className="text-ink-faint hover:text-danger disabled:opacity-30"
                  disabled={conditions.length === 1}
                  title="Remove condition"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {index < conditions.length - 1 && (
                <div className="flex items-center mb-2">
                  <select
                    className="text-xs border rounded px-2 py-1 nodrag bg-surface"
                    value={logic}
                    onChange={(e) =>
                      updateLogic(e.target.value as "AND" | "OR")
                    }
                    onMouseDown={(e) => e.stopPropagation()}
                  >
                    <option value="AND">AND</option>
                    <option value="OR">OR</option>
                  </select>
                </div>
              )}
            </div>
          ))}

          <button
            onClick={addCondition}
            className="w-full mt-2 text-xs border border-dashed border-line-strong rounded px-2 py-1.5 text-ink-muted hover:border-accent hover:text-accent-ink hover:bg-surface transition-colors"
            onMouseDown={(e) => e.stopPropagation()}
          >
            Add condition
          </button>

          <div className="mt-3 pt-3 border-t border-line">
            <div className="text-xs font-medium text-ink mb-2">Lanes</div>
            <div className="flex gap-2">
              <div className="flex-1 px-2 py-1 rounded bg-success-soft border border-success-line">
                <label className="text-xs text-success-ink font-medium">
                  Green
                </label>
              </div>
              <div className="flex-1 px-2 py-1 rounded bg-danger-soft border border-danger-line">
                <label className="text-xs text-danger-ink font-medium">
                  Red
                </label>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="text-xs text-ink-muted mt-1">{getRuleDisplay()}</div>

      {/* True Output Handle */}
      <Handle
        type="source"
        position={Position.Right}
        id="true"
        style={{ top: "40%" }}
        className="w-3 h-3 bg-success"
      />

      {/* False Output Handle */}
      <Handle
        type="source"
        position={Position.Right}
        id="false"
        style={{ top: "60%" }}
        className="w-3 h-3 bg-danger"
      />
    </div>
  );
};
