"use client";

import { Clapperboard, Film, Loader2, Trash2, Upload } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useI18n } from "@/components/i18n-provider";
import { studio, type RoomSummary } from "@/lib/studio";
import { ToolGrid } from "./tool-grid";

export function formatClock(seconds: number) {
  const s = Math.max(0, seconds);
  const m = Math.floor(s / 60);
  return `${String(m).padStart(2, "0")}:${(s - m * 60).toFixed(1).padStart(4, "0")}`;
}

/** La marca y la zona para subir: la cabecera de la columna izquierda, como en el Editing Room de Higgsfield. */
export function UploadCard({ onError }: { onError: (message: string) => void }) {
  const { t } = useI18n();
  const r = t.editingRoom;
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState<"" | "upload" | "analyze">("");

  async function start(file: File) {
    onError("");
    try {
      setBusy("upload");
      const up = await studio.upload(file);
      setBusy("analyze");
      const project = await studio.roomCreate(up.url, file.name.replace(/\.[^.]+$/, "").slice(0, 120));
      router.push(`/editing-room/${project.id}`);
    } catch (e) {
      onError(e instanceof Error ? e.message : String(e));
      setBusy("");
    }
  }

  return (
    <div className="rounded-3xl bg-surface-2 p-4">
      <div className="mb-3 text-center">
        <p className="text-xs font-semibold text-fg-2">HF Studio</p>
        <p className="select-none text-3xl font-black uppercase leading-none tracking-tight text-fg">Editing Room</p>
      </div>
      <button
        type="button"
        disabled={!!busy}
        onClick={() => input.current?.click()}
        className="flex w-full flex-col items-center gap-2 rounded-2xl border border-dashed border-line-2 px-4 py-6 text-center hover:bg-glass disabled:opacity-80"
      >
        <span className="flex size-10 items-center justify-center rounded-full bg-surface-5">
          {busy ? <Loader2 className="size-5 animate-spin" /> : <Upload className="size-5" />}
        </span>
        <span className="text-sm font-semibold">{busy === "upload" ? r.uploading : busy === "analyze" ? r.analyzing : r.upload}</span>
        <span className="text-xs text-fg-3">{r.uploadHint}</span>
      </button>
      <input
        ref={input}
        type="file"
        accept="video/mp4"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (f) void start(f);
        }}
      />
    </div>
  );
}

/** /editing-room: subir un video y los proyectos guardados («Mis videos»). */
export function EditingRoomHome() {
  const { t } = useI18n();
  const r = t.editingRoom;
  const [projects, setProjects] = useState<RoomSummary[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    studio.roomProjects().then((x) => setProjects(x.projects), (e) => {
      setProjects([]);
      setError(e instanceof Error ? e.message : String(e));
    });
  }, []);

  async function remove(id: string) {
    if (!window.confirm(r.confirmRemove)) return;
    setError("");
    try {
      await studio.roomDelete(id);
      setProjects((list) => (list ?? []).filter((p) => p.id !== id));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      // Sin respuesta clara: la lista del servidor dice si el borrado llegó a hacerse.
      studio.roomProjects().then((x) => setProjects(x.projects), () => {});
    }
  }

  return (
    <div className="flex min-h-[calc(100vh-56px)] w-full gap-4 bg-black p-4">
      <aside className="flex w-[300px] shrink-0 flex-col gap-3">
        <UploadCard onError={setError} />
        <ToolGrid disabled />
      </aside>
      <main className="flex min-w-0 flex-1 flex-col rounded-3xl bg-surface-1 p-5">
        <div className="mb-5 flex items-center gap-2 text-sm">
          <span className="flex items-center gap-1.5 rounded-lg bg-surface-4 px-3 py-1.5 font-semibold">
            <Film className="size-4" /> {r.tabVideos}
          </span>
          <p className="ml-3 text-fg-3">{r.tagline}</p>
        </div>
        {error && <p className="mb-4 rounded-2xl border border-danger/50 bg-danger/10 p-3 text-sm text-danger">{error}</p>}
        {projects === null ? (
          <Loader2 className="m-auto size-6 animate-spin text-fg-3" />
        ) : projects.length === 0 ? (
          <div className="m-auto flex flex-col items-center gap-3 text-center text-fg-3">
            <Clapperboard className="size-10" />
            <p className="max-w-sm text-sm">{r.empty}</p>
          </div>
        ) : (
          <div className="grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-4">
            {projects.map((p) => (
              <div key={p.id} className="group relative overflow-hidden rounded-2xl bg-surface-3">
                <Link href={`/editing-room/${p.id}`} className="block">
                  {/* El primer cuadro del video local del proyecto como portada. */}
                  <video src={`${studio.roomSource(p.id)}#t=0.5`} muted playsInline preload="metadata" className="aspect-video w-full bg-black object-cover" />
                  <div className="p-3">
                    <p className="truncate text-sm font-semibold">{p.title}</p>
                    <p className="text-xs text-fg-3">
                      {formatClock(p.duration ?? 0)} · {r.editCount(p.edit_count)}
                    </p>
                  </div>
                </Link>
                <button
                  type="button"
                  aria-label={r.remove}
                  onClick={() => void remove(p.id)}
                  className="absolute right-2 top-2 hidden size-8 items-center justify-center rounded-full bg-black/70 text-fg-2 hover:text-danger group-hover:flex"
                >
                  <Trash2 className="size-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
