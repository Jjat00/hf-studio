"use client";

import clsx from "clsx";
import { Check, Hash } from "lucide-react";
import { useState } from "react";
import { useI18n } from "@/components/i18n-provider";

/** Referencia corta de una salida, la misma que da la API (`refs.py`): 6 caracteres de la generación y su número. */
export function outputRef(generationId: string, index: number): string {
  return `${generationId.replace(/-/g, "").slice(0, 6).toLowerCase()}-${index + 1}`;
}

/**
 * Chip con la referencia de una salida («#a3f2c1-2»): el usuario la dicta a su agente (MCP o CLI) para elegir esa
 * imagen o video. Un clic la copia.
 */
export function OutputRef({ generationId, index, className }: { generationId: string; index: number; className?: string }) {
  const { t } = useI18n();
  const ref = outputRef(generationId, index);
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      title={t.generation.refTitle(ref)}
      onClick={(e) => {
        e.stopPropagation();
        void navigator.clipboard?.writeText(ref).then(() => {
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        });
      }}
      className={clsx("flex items-center gap-0.5 rounded-md bg-black/60 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-white hover:bg-black/80", className)}
    >
      {copied ? <Check className="size-3" /> : <Hash className="size-3" />}
      {ref}
    </button>
  );
}
