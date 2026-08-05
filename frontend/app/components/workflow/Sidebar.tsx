import React from "react";
import { getSidebarNodes } from "./nodeConfig";

export const Sidebar: React.FC = () => {
  const onDragStart = (event: React.DragEvent, nodeType: string) => {
    event.dataTransfer.setData("application/reactflow", nodeType);
    event.dataTransfer.effectAllowed = "move";
  };

  return (
    <div className="absolute left-4 top-20 bg-surface ui-panel rounded-lg shadow-lg p-4 w-64 z-10">
      <h3 className="font-display font-bold text-xs mb-3 text-accent ui-glow tracking-[0.18em] uppercase">
        The Garage
      </h3>

      <div className="space-y-2">
        {getSidebarNodes().map(([type, config]) => {
          const Icon = config.icon;
          return (
            <div
              key={type}
              className="flex items-center gap-2 p-3 rounded-md bg-sunk ui-inset cursor-move hover:bg-accent-soft transition-colors"
              onDragStart={(event) => onDragStart(event, type)}
              draggable
            >
              <Icon className="w-5 h-5 text-accent-ink" />
              <div>
                <div className="font-medium text-sm text-ink-strong">
                  {config.label}
                </div>
                <div className="text-xs text-ink-muted">
                  {config.description}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
