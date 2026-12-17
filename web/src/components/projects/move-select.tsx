"use client";

import clsx from "clsx";
import { useI18n } from "@/components/i18n-provider";
import type { ProjectSummary } from "@/lib/types";

/** Destino de «Mover a…»: un proyecto (sin carpeta), una carpeta de un proyecto o fuera de todo proyecto. */
export type MoveTarget = { projectId: string | null; folderId: string | null };

function encode(t: MoveTarget): string {
  if (!t.projectId) return "none";
  return t.folderId ? `f:${t.projectId}:${t.folderId}` : `p:${t.projectId}`;
}

function decode(value: string): MoveTarget | null {
  if (value === "none") return { projectId: null, folderId: null };
  const [kind, project, folder] = value.split(":");
  if (kind === "p" && project) return { projectId: project, folderId: null };
  if (kind === "f" && project && folder) return { projectId: project, folderId: folder };
  return null;
}

/**
 * Selector «Mover a…» con cada proyecto de Cinema Studio y sus carpetas. Con `current`, marca dónde está ahora;
 * sin él (varias seleccionadas), empieza en «Mover a…».
 */
export function MoveSelect({
  projects,
  current,
  disabled,
  onMove,
  className,
}: {
  projects: ProjectSummary[];
  current?: MoveTarget;
  disabled?: boolean;
  onMove: (target: MoveTarget) => void;
  className?: string;
}) {
  const { t } = useI18n();
  const p = t.projects;
  return (
    <select
      value={current ? encode(current) : ""}
      disabled={disabled}
      onChange={(e) => {
        const target = decode(e.target.value);
        if (target) onMove(target);
      }}
      aria-label={p.moveTo}
      className={clsx("h-9 max-w-64 rounded-xl bg-surface-4 px-2 text-sm font-semibold text-fg disabled:opacity-40", className)}
    >
      {!current && <option value="">{p.moveTo}</option>}
      {projects.map((pr) => (
        <optgroup key={pr.id} label={pr.name}>
          <option value={`p:${pr.id}`}>
            {pr.name} {p.wholeProject}
          </option>
          {(pr.folders ?? []).map((f) => (
            <option key={f.id} value={`f:${pr.id}:${f.id}`}>
              {pr.name} › {f.name}
            </option>
          ))}
        </optgroup>
      ))}
      <option value="none">{p.noProject}</option>
    </select>
  );
}
