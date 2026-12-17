"use client";

import clsx from "clsx";
import { AtSign, Check, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useI18n } from "@/components/i18n-provider";
import { CATEGORIES } from "@/components/studio/element-refs";
import { studio } from "@/lib/studio";
import type { ElementCategory } from "@/lib/types";

/** La salida de una generación que se puede nombrar (su índice en `outputs`). */
export type NameSource = { generationId: string; index: number; kind: "image" | "video" };

const NAME = /^[a-z][a-z0-9_]{1,31}$/;

/** Convierte lo que escribe el usuario en un nombre válido: «Jake Ruiz» → «jake_ruiz». */
function cleanName(raw: string): string {
  return raw
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/^@/, "")
    .replace(/[^a-z0-9_]+/g, "_")
    .slice(0, 32);
}

/**
 * Botón «Nombrar» de un visor: guarda la creación como elemento con un nombre para citarla con @nombre en Supercomputer,
 * Cinema Studio o el MCP. Las teclas no salen del formulario (el visor usa las flechas y Esc).
 */
export function NameCreation({ source, className }: { source: NameSource; className?: string }) {
  const { t } = useI18n();
  const e = t.elements;
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [category, setCategory] = useState<ElementCategory>("character");
  const [description, setDescription] = useState("");
  const [frame, setFrame] = useState<"first" | "last">("first");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  // Nombres que ya tiene esta salida (se nombró antes, aquí o desde un agente): el visor los muestra al abrirse.
  const [existing, setExisting] = useState<string[]>([]);
  const [another, setAnother] = useState(false);
  const valid = NAME.test(name);
  useEffect(() => {
    let live = true;
    studio
      .elementsOf(source.generationId)
      .then((r) => {
        if (!live) return;
        const mine = r.elements.filter((el) => (el.sources ?? []).some((x) => x.generation_id === source.generationId && x.output_index === source.index));
        setExisting(mine.map((el) => el.mention));
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [source.generationId, source.index]);
  const named = existing;

  async function save() {
    if (!valid || busy) return;
    setBusy(true);
    setError(null);
    try {
      const el = await studio.nameGeneration({
        name,
        category,
        description: description.trim(),
        sources: [{ generation_id: source.generationId, output_index: source.index, ...(source.kind === "video" ? { frame } : {}) }],
      });
      setSaved(el.name);
      setExisting((prev) => [...prev, el.mention]);
      setAnother(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const field = "w-full rounded-lg border border-line bg-surface-3 px-3 py-2 text-sm text-fg outline-none focus:border-line-2";
  return (
    <div className={clsx("relative", className)} onClick={(ev) => ev.stopPropagation()}>
      <button
        type="button"
        onClick={() => {
          setOpen(!open);
          setSaved(null);
        }}
        title={named.length ? e.alreadyNamed(named.join(", ")) : e.nameTitle}
        className={clsx(
          "flex h-9 max-w-56 items-center gap-1.5 rounded-lg px-3 text-sm",
          named.length ? "bg-lime/20 font-mono font-semibold text-lime hover:bg-lime/30" : "bg-surface-2/90 text-fg-2 hover:text-fg",
        )}
      >
        {named.length ? <Check className="size-4 shrink-0" /> : <AtSign className="size-4" />}
        <span className="truncate">{named.length ? named.join(" ") : e.nameAction}</span>
      </button>
      {open && (
        <div
          role="dialog"
          aria-label={e.nameTitle}
          onKeyDown={(ev) => {
            ev.stopPropagation();
            if (ev.key === "Escape") setOpen(false);
          }}
          className="absolute top-11 right-0 z-10 w-80 space-y-3 rounded-2xl border border-line-2 bg-surface-1 p-4 text-left shadow-xl"
        >
          <div>
            <p className="text-sm font-semibold text-fg">{e.nameTitle}</p>
            <p className="mt-1 text-xs text-fg-3">{e.nameIntro}</p>
          </div>
          {saved ? (
            <p className="flex items-center gap-2 rounded-lg bg-lime/15 px-3 py-2 text-sm text-lime">
              <Check className="size-4" /> {e.named(saved)}
            </p>
          ) : existing.length && !another ? (
            <div className="space-y-2">
              <p className="rounded-lg bg-lime/15 px-3 py-2 text-sm text-lime">{e.alreadyNamed(existing.join(", "))}</p>
              <button type="button" onClick={() => setAnother(true)} className="h-8 w-full rounded-lg bg-surface-3 text-xs font-medium text-fg-2 hover:text-fg">
                {e.nameAnother}
              </button>
            </div>
          ) : (
            <>
              <label className="block">
                <span className="mb-1 block text-xs text-fg-3">{e.name}</span>
                <span className="flex items-center gap-1 rounded-lg border border-line bg-surface-3 pl-3 focus-within:border-line-2">
                  <span className="font-mono text-sm text-fg-3">@</span>
                  <input
                    autoFocus
                    value={name}
                    onChange={(ev) => setName(cleanName(ev.target.value))}
                    onKeyDown={(ev) => ev.key === "Enter" && void save()}
                    placeholder={e.namePlaceholder}
                    className="w-full bg-transparent py-2 pr-3 font-mono text-sm text-fg outline-none"
                  />
                </span>
                <span className="mt-1 block text-[11px] text-fg-4">{e.nameHint}</span>
              </label>
              <div className="flex flex-wrap gap-1">
                {CATEGORIES.map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => setCategory(c)}
                    className={clsx("h-7 rounded-lg px-2.5 text-xs font-medium", category === c ? "bg-surface-5 text-fg" : "bg-surface-3 text-fg-3 hover:text-fg-2")}
                  >
                    {e.categoryOne[c]}
                  </button>
                ))}
              </div>
              {source.kind === "video" && (
                <div className="flex items-center gap-2 text-xs text-fg-3">
                  {e.nameFrame}
                  {(["first", "last"] as const).map((f) => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => setFrame(f)}
                      className={clsx("h-7 rounded-lg px-2.5 font-medium", frame === f ? "bg-surface-5 text-fg" : "bg-surface-3 hover:text-fg-2")}
                    >
                      {e.frames[f]}
                    </button>
                  ))}
                </div>
              )}
              <textarea
                value={description}
                onChange={(ev) => setDescription(ev.target.value.slice(0, 500))}
                rows={2}
                placeholder={e.nameDescription}
                className={clsx(field, "resize-none")}
              />
              {error && <p className="text-xs text-danger">{error}</p>}
              <button
                type="button"
                onClick={() => void save()}
                disabled={!valid || busy}
                className="flex h-9 w-full items-center justify-center gap-2 rounded-lg bg-lime text-sm font-semibold text-black disabled:opacity-40"
              >
                {busy && <Loader2 className="size-4 animate-spin" />}
                {e.nameSave}
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
