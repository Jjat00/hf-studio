"use client";

import clsx from "clsx";
import { Clapperboard } from "lucide-react";
import { useEffect, useState } from "react";
import { useI18n } from "@/components/i18n-provider";
import { MoveSelect, type MoveTarget } from "@/components/projects/move-select";
import { studio } from "@/lib/studio";
import type { ProjectSummary } from "@/lib/types";

/**
 * Dónde está una generación en Cinema Studio (proyecto › carpeta) y su «Mover a…», para el visor. Las teclas y los
 * clics no salen de aquí: el visor usa las flechas para pasar de una salida a otra y el clic en el fondo lo cierra.
 */
/** `inline`: dentro de una fila del visor; sin él, flota abajo a la izquierda (el Lightbox). */
export function CreationPlace({ generationId, inline = false }: { generationId: string; inline?: boolean }) {
  const { t } = useI18n();
  const p = t.projects;
  const [place, setPlace] = useState<MoveTarget | null>(null);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    // El visor la monta con `key` = generación: cada salida empieza de cero.
    let live = true;
    Promise.all([studio.get(generationId), studio.projects()])
      .then(([g, r]) => {
        if (!live) return;
        setProjects(r.projects);
        setPlace({ projectId: g.project_id ?? null, folderId: g.folder_id ?? null });
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [generationId]);

  if (!place) return null;
  const project = projects.find((x) => x.id === place.projectId);
  const folder = project?.folders?.find((f) => f.id === place.folderId);

  async function move(target: MoveTarget) {
    try {
      await studio.move([generationId], target.projectId, target.folderId);
      setPlace(target);
      setNotice(p.moved(1));
    } catch (e) {
      setNotice(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <div
      onClick={(e) => e.stopPropagation()}
      onKeyDown={(e) => e.stopPropagation()}
      className={clsx(
        "flex max-w-[calc(100vw-1.5rem)] flex-wrap items-center gap-2 rounded-xl bg-surface-2/90 p-1.5 pl-3 text-sm text-fg-2",
        !inline && "absolute bottom-3 left-3 z-10",
      )}
    >
      <Clapperboard className="size-4 shrink-0" />
      <span className="min-w-0 truncate">
        {project ? (
          <>
            {p.inPlace}: <b className="text-fg">{project.name}</b>
            {folder && <b className="text-fg"> › {folder.name}</b>}
          </>
        ) : (
          p.notInProject
        )}
      </span>
      <MoveSelect projects={projects} current={place} onMove={(target) => void move(target)} />
      {notice && <span className="px-1 text-xs text-fg-3">{notice}</span>}
    </div>
  );
}
