"use client";

import clsx from "clsx";
import { Brush, ChevronRight, MapPin, SunMedium, SwitchCamera, UserRound, Video } from "lucide-react";
import { useI18n } from "@/components/i18n-provider";
import type { RoomTool } from "@/lib/studio";

export const TOOL_ORDER: RoomTool[] = ["swap_person", "location", "camera_move", "angle", "brush", "relight"];

export const TOOL_ICON: Record<RoomTool, React.ComponentType<{ className?: string }>> = {
  relight: SunMedium,
  angle: SwitchCamera,
  camera_move: Video,
  location: MapPin,
  swap_person: UserRound,
  brush: Brush,
};

/** Las seis herramientas en dos columnas, como en el Editing Room de Higgsfield. */
export function ToolGrid({ onPick, disabled }: { onPick?: (tool: RoomTool) => void; disabled?: boolean }) {
  const { t } = useI18n();
  const r = t.editingRoom;
  return (
    <div className="grid grid-cols-2 gap-2">
      {TOOL_ORDER.map((tool) => {
        const Icon = TOOL_ICON[tool];
        return (
          <button
            key={tool}
            type="button"
            disabled={disabled}
            onClick={() => onPick?.(tool)}
            title={r.toolHints[tool]}
            className={clsx(
              "flex min-h-[72px] flex-col justify-between rounded-2xl bg-surface-2 p-3 text-left",
              disabled ? "cursor-default opacity-60" : "hover:bg-surface-4",
            )}
          >
            <span className="flex w-full items-center justify-between text-fg-2">
              <Icon className="size-4" />
              <ChevronRight className="size-4 text-fg-3" />
            </span>
            <span className="text-sm font-semibold">{r.tools[tool]}</span>
          </button>
        );
      })}
    </div>
  );
}
