"use client";

import clsx from "clsx";
import { ChevronLeft, Download, Eye, EyeOff, History, Loader2, Pause, Play, Scissors, Trash2, Volume2, VolumeX, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useI18n } from "@/components/i18n-provider";
import { formatUsd, studio, type RoomEdit, type RoomPresets, type RoomProject, type RoomTool, type RoomVersion } from "@/lib/studio";
import { formatClock } from "./home";
import { ToolGrid, TOOL_ICON } from "./tool-grid";
import { ToolPanel, type ToolDraft } from "./tool-panel";

/** Estados de una generación que todavía pueden cambiar solos (se sigue consultando el proyecto). */
const SETTLED = new Set(["completed", "failed", "canceled", "missing", "awaiting_approval"]);
const moving = (status?: string) => !!status && !SETTLED.has(status);

export function selectedVersion(e: RoomEdit): RoomVersion | undefined {
  return e.versions.find((v) => v.generation_id === e.selected) ?? e.versions[e.versions.length - 1];
}

type View = "final" | "split" | "compare";
type Range = { start: number; end: number }; // ms

/** Editor de un proyecto: herramientas a la izquierda, reproductor en el centro y la línea de tiempo abajo. */
export function EditingRoomEditor({ id }: { id: string }) {
  const { t } = useI18n();
  const r = t.editingRoom;
  const [project, setProject] = useState<RoomProject | null>(null);
  const [presets, setPresets] = useState<RoomPresets | null>(null);
  const [error, setError] = useState("");
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [muted, setMuted] = useState(false);
  const [view, setView] = useState<View>("split");
  const [comparePos, setComparePos] = useState(50);
  const [tool, setTool] = useState<RoomTool | null>(null);
  const [activeEdit, setActiveEdit] = useState<string | null>(null);
  const [draft, setDraft] = useState<Range | null>(null);
  const [versionOf, setVersionOf] = useState<RoomEdit | null>(null); // generar otra versión de esta edición
  const [menu, setMenu] = useState<"" | "export" | "history">("");
  const [normalize, setNormalize] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [notice, setNotice] = useState("");
  const main = useRef<HTMLVideoElement>(null);
  const over = useRef<HTMLVideoElement>(null);
  const orig = useRef<HTMLVideoElement>(null);

  const load = useCallback(async () => {
    try {
      setProject(await studio.roomProject(id));
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [id]);
  const [beat, setBeat] = useState(0); // cada consulta del sondeo programa la siguiente, aunque falle

  useEffect(() => {
    let alive = true;
    studio.roomProject(id).then(
      (p) => alive && setProject(p),
      (e) => alive && setError(e instanceof Error ? e.message : String(e)),
    );
    studio.roomPresets().then((p) => alive && setPresets(p), () => {});
    return () => {
      alive = false;
    };
  }, [id]);

  // Mientras una versión o una exportación sigue en curso, el proyecto se vuelve a leer cada pocos segundos.
  const pending = !!project && (project.edits.some((e) => e.versions.some((v) => moving(v.status))) || project.exports.some((x) => moving(x.status)));
  useEffect(() => {
    if (!pending) return;
    let alive = true;
    const timer = setTimeout(() => {
      void load().finally(() => alive && setBeat((b) => b + 1));
    }, 4000);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [pending, beat, load]);

  const duration = project?.media.duration ?? 0;
  const edits = useMemo(() => project?.edits ?? [], [project]);
  const ms = time * 1000;
  // La edición que se ve ahora: visible, con su versión elegida lista, y el cursor dentro de su tramo.
  const live = edits.find((e) => {
    const v = selectedVersion(e);
    return !e.hidden && v?.status === "completed" && v.file_url && ms >= e.start_ms && ms < e.end_ms;
  });
  const liveUrl = live ? studio.roomFile(selectedVersion(live)!.file_url!) : null;

  // Sincroniza la versión superpuesta y el original de la vista dividida con el video principal, cuadro a cuadro.
  useEffect(() => {
    let frame = 0;
    const tick = () => {
      const m = main.current;
      if (m) {
        const now = m.currentTime;
        setTime((prev) => (Math.abs(prev - now) > 0.03 ? now : prev));
        const o = over.current;
        if (o && live) {
          const len = (live.end_ms - live.start_ms) / 1000;
          // La versión dura distinto que su tramo (3,71 s por 4): se reproduce a la velocidad que la ajusta, como
          // al exportar; el salto solo corrige una deriva real o un cambio de posición.
          const rate = (o.duration || len) / len;
          if (Number.isFinite(rate) && Math.abs(o.playbackRate - rate) > 0.001) o.playbackRate = rate;
          const local = ((now - live.start_ms / 1000) / len) * (o.duration || len);
          if (Math.abs(o.currentTime - local) > 0.12) o.currentTime = Math.max(0, local);
          if (m.paused !== o.paused) void (m.paused ? o.pause() : o.play().catch(() => {}));
        }
        const s = orig.current;
        if (s) {
          if (Math.abs(s.currentTime - now) > 0.12) s.currentTime = now;
          if (m.paused !== s.paused) void (m.paused ? s.pause() : s.play().catch(() => {}));
        }
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [live]);

  const seek = (seconds: number) => {
    const m = main.current;
    if (m) m.currentTime = Math.min(Math.max(0, seconds), duration);
    setTime(Math.min(Math.max(0, seconds), duration));
  };
  const toggle = () => {
    const m = main.current;
    if (!m) return;
    if (m.paused) void m.play().catch(() => {});
    else m.pause();
  };

  function defaultRange(pick: RoomTool): Range {
    const need = (presets?.tools.find((x) => x.id === pick)?.min_seconds ?? 4) * 1000;
    const total = Math.round(duration * 1000);
    let start = Math.round(ms);
    let end = Math.min(total, start + Math.max(need, 4000));
    if (end - start < need) start = Math.max(0, end - Math.max(need, 4000));
    // Que no pise otra edición: empieza donde termine la que lo tape.
    const clash = edits.find((e) => start < e.end_ms && e.start_ms < end);
    if (clash) {
      start = clash.end_ms;
      end = Math.min(total, start + Math.max(need, 4000));
    }
    return { start, end };
  }

  function pickTool(pick: RoomTool) {
    setTool(pick);
    setActiveEdit(null);
    setVersionOf(null);
    setDraft(defaultRange(pick));
  }
  function closeTool() {
    setTool(null);
    setDraft(null);
    setVersionOf(null);
  }
  function selectEdit(e: RoomEdit) {
    setActiveEdit(e.id);
    setTool(null);
    setDraft(null);
    setVersionOf(null);
    seek(e.start_ms / 1000);
  }

  async function mutate(run: () => Promise<RoomProject>) {
    setError("");
    try {
      setProject(await run());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function exportVideo(kind: "final" | "split") {
    setExporting(true);
    await mutate(async () => {
      const res = await studio.roomExport(id, kind, normalize);
      if (res.skipped.length) setNotice(r.skippedNotice(res.skipped.length));
      return res.project;
    });
    setExporting(false);
  }

  if (!project) {
    return (
      <div className="flex min-h-[calc(100vh-56px)] items-center justify-center bg-black">
        {error ? <p className="text-sm text-danger">{error}</p> : <Loader2 className="size-6 animate-spin text-fg-3" />}
      </div>
    );
  }

  const editing = activeEdit ? edits.find((e) => e.id === activeEdit) ?? null : null;
  // Ediciones visibles cuya versión elegida no está lista: al exportar saldrían sin editar.
  const notReady = edits
    .filter((e) => !e.hidden && selectedVersion(e)?.status !== "completed")
    .map((e) => ({ edit: e, ready: [...e.versions].reverse().find((v) => v.status === "completed" && v.file_url) }));
  const aspect = `${project.media.width} / ${project.media.height}`;
  const toolDraft: ToolDraft | null =
    tool && draft ? { tool, range: draft, editId: versionOf?.id ?? null, params: versionOf?.params ?? null } : null;

  return (
    <div className="flex min-h-[calc(100vh-56px)] w-full gap-3 bg-black p-3">
      {/* Columna de herramientas */}
      <aside className="sticky top-[68px] flex h-[calc(100vh-80px)] w-[300px] shrink-0 flex-col gap-3 overflow-y-auto">
        {toolDraft && presets ? (
          <ToolPanel
            key={`${toolDraft.tool}-${toolDraft.editId ?? "new"}`}
            projectId={id}
            presets={presets}
            draft={toolDraft}
            duration={duration}
            onRange={(range) => setDraft(range)}
            onClose={closeTool}
            onRefresh={() => void load()}
            onDone={(next, editId) => {
              setProject(next);
              closeTool();
              setActiveEdit(editId);
            }}
          />
        ) : editing ? (
          <EditPanel
            edit={editing}
            onBack={() => setActiveEdit(null)}
            onPatch={(body) => void mutate(() => studio.roomEditPatch(id, editing.id, body))}
            onRemove={() => {
              setActiveEdit(null);
              void mutate(() => studio.roomEditDelete(id, editing.id));
            }}
            onNewVersion={() => {
              if (!editing.tool) return;
              setTool(editing.tool);
              setVersionOf(editing);
              setDraft({ start: editing.start_ms, end: editing.end_ms });
              setActiveEdit(null);
            }}
          />
        ) : (
          <>
            <div className="rounded-3xl bg-surface-2 p-4">
              <Link href="/editing-room" className="mb-2 flex items-center gap-1 text-xs text-fg-3 hover:text-fg">
                <ChevronLeft className="size-3.5" /> {r.back}
              </Link>
              <p className="truncate text-lg font-bold">{project.title}</p>
              <p className="text-xs text-fg-3">
                {formatClock(duration)} · {r.scenes(project.scenes.length)} · {r.editCount(edits.length)}
              </p>
            </div>
            <ToolGrid onPick={pickTool} disabled={!presets} />
            <p className="px-1 text-xs text-fg-3">{r.tagline}</p>
          </>
        )}
      </aside>

      {/* Centro: reproductor y línea de tiempo */}
      <main className="flex min-w-0 flex-1 flex-col rounded-3xl bg-surface-1 p-3">
        <div className="mb-2 flex items-center gap-2">
          {(["split", "compare", "final"] as View[]).map((v) => (
            <button key={v} type="button" onClick={() => setView(v)}
              className={clsx("rounded-lg px-3 py-1.5 text-xs font-semibold", view === v ? "bg-surface-5 text-fg" : "text-fg-3 hover:text-fg")}>
              {r.views[v]}
            </button>
          ))}
          <div className="relative ml-auto flex items-center gap-2">
            <button type="button" onClick={() => setMenu(menu === "history" ? "" : "history")}
              className="flex items-center gap-1.5 rounded-xl bg-surface-3 px-3 py-1.5 text-xs font-semibold hover:bg-surface-4">
              <History className="size-3.5" /> {r.editCount(edits.length)}
            </button>
            <button type="button" onClick={() => setMenu(menu === "export" ? "" : "export")}
              className="flex items-center gap-1.5 rounded-xl bg-white px-3 py-1.5 text-xs font-semibold text-black hover:bg-white/90">
              {exporting ? <Loader2 className="size-3.5 animate-spin" /> : <Download className="size-3.5" />} {r.export}
            </button>
            {menu === "history" && (
              <Popover onClose={() => setMenu("")}>
                {edits.length === 0 && <p className="p-2 text-xs text-fg-3">—</p>}
                {edits.map((e) => {
                  const Icon = e.tool ? TOOL_ICON[e.tool] : History;
                  const v = selectedVersion(e);
                  return (
                    <button key={e.id} type="button" onClick={() => { selectEdit(e); setMenu(""); }}
                      className="flex w-full items-center gap-2 rounded-lg p-2 text-left text-xs hover:bg-surface-4">
                      <Icon className="size-3.5 text-fg-2" />
                      <span className="flex-1 truncate">{e.tool ? r.tools[e.tool] : e.label ?? e.model}</span>
                      <span className="text-fg-3">{formatClock(e.start_ms / 1000)}</span>
                      <StatusDot status={v?.status} />
                    </button>
                  );
                })}
              </Popover>
            )}
            {menu === "export" && (
              <Popover onClose={() => setMenu("")}>
                {notReady.length > 0 && (
                  <div className="mb-1 rounded-lg bg-warning/10 p-2 text-xs text-warning">
                    <p>{r.notReady(notReady.length)}</p>
                    {notReady.map(({ edit, ready }) =>
                      ready ? (
                        <button key={edit.id} type="button" className="mt-1 block underline"
                          onClick={() => void mutate(() => studio.roomEditPatch(id, edit.id, { selected: ready.generation_id }))}>
                          {r.useReady(edit.tool ? r.tools[edit.tool] : edit.label ?? "", edit.versions.indexOf(ready) + 1)}
                        </button>
                      ) : null,
                    )}
                  </div>
                )}
                <button type="button" disabled={exporting} onClick={() => void exportVideo("final")}
                  className="w-full rounded-lg p-2 text-left text-sm font-semibold hover:bg-surface-4">{r.exportFinal}</button>
                <button type="button" disabled={exporting} onClick={() => void exportVideo("split")}
                  className="w-full rounded-lg p-2 text-left text-sm hover:bg-surface-4">{r.exportSplit}</button>
                <label className="flex items-center gap-2 p-2 text-xs text-fg-2">
                  <input type="checkbox" checked={normalize} onChange={(e) => setNormalize(e.target.checked)} /> {r.normalize}
                </label>
                {project.exports.length > 0 && <p className="mt-1 border-t border-line px-2 pt-2 text-[11px] uppercase tracking-wide text-fg-3">{r.exports}</p>}
                {[...project.exports].reverse().map((x) => (
                  <div key={x.generation_id} className="flex items-center gap-2 p-2 text-xs">
                    <span className="flex-1">{x.view === "split" ? r.exportSplit : r.exportFinal}</span>
                    {x.status === "completed" && x.file_url ? (
                      <a href={studio.roomFile(x.file_url)} download className="flex items-center gap-1 font-semibold text-lime">
                        <Download className="size-3.5" /> {r.download}
                      </a>
                    ) : x.status === "failed" ? (
                      <span className="text-danger" title={x.error ?? ""}>{r.failed}</span>
                    ) : (
                      <Loader2 className="size-3.5 animate-spin text-fg-3" />
                    )}
                  </div>
                ))}
              </Popover>
            )}
          </div>
        </div>
        {error && <p className="mb-2 rounded-xl border border-danger/50 bg-danger/10 p-2 text-xs text-danger">{error}</p>}
        {notice && (
          <p className="mb-2 flex items-center gap-2 rounded-xl border border-warning/40 bg-warning/10 p-2 text-xs text-warning">
            {notice}
            <button type="button" aria-label="OK" onClick={() => setNotice("")} className="ml-auto"><X className="size-3.5" /></button>
          </p>
        )}

        {/* El alto es fijo y el ancho sale de la proporción del video: así el cuadro nunca queda en cero. */}
        <div className="flex h-[56vh] min-h-[280px] items-center justify-center py-2">
          <div className={clsx("flex h-full max-w-full", view === "split" ? "flex-col items-center gap-2" : "items-center justify-center")}>
            <Frame aspect={aspect} label={view === "split" ? r.final : null} height={view === "split" ? "calc(50% - 4px)" : "100%"}>
              <video ref={main} src={studio.roomSource(id)} muted={muted} playsInline preload="auto"
                onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onClick={toggle}
                className="absolute inset-0 size-full object-contain" />
              {/* La versión editada encima del original durante su tramo; en Comparar, solo a la derecha del corte. */}
              {liveUrl && (
                <video key={liveUrl} ref={over} src={liveUrl} muted playsInline preload="auto"
                  style={view === "compare" ? { clipPath: `inset(0 0 0 ${comparePos}%)` } : undefined}
                  className="pointer-events-none absolute inset-0 size-full object-contain" />
              )}
              {view === "compare" && <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-white" style={{ left: `${comparePos}%` }} />}
              {view === "compare" && (
                <input type="range" min={0} max={100} value={comparePos} onChange={(e) => setComparePos(Number(e.target.value))}
                  aria-label={r.views.compare} className="absolute inset-x-0 bottom-2 mx-auto w-2/3" />
              )}
            </Frame>
            {view === "split" && (
              <Frame aspect={aspect} label={r.original} height="calc(50% - 4px)">
                <video ref={orig} src={studio.roomSource(id)} muted playsInline preload="auto" className="absolute inset-0 size-full object-contain" />
              </Frame>
            )}
          </div>
        </div>

        <Timeline
          project={project}
          time={time}
          draft={draft}
          activeEdit={activeEdit}
          onSeek={seek}
          onDraft={tool && !versionOf ? (range) => setDraft(range) : undefined}
          onSelect={selectEdit}
          onHide={(e) => void mutate(() => studio.roomEditPatch(id, e.id, { hidden: !e.hidden }))}
          onRemoveCut={(cut) => void mutate(() => studio.roomCuts(id, project.cuts_ms.filter((c) => c !== cut)))}
        />

        <div className="mt-2 flex items-center gap-2">
          <button type="button" onClick={toggle} aria-label={playing ? r.pause : r.play} className="flex size-9 items-center justify-center rounded-full hover:bg-surface-4">
            {playing ? <Pause className="size-4" /> : <Play className="size-4" />}
          </button>
          <button type="button" onClick={() => setMuted(!muted)} aria-label={muted ? r.unmute : r.mute} className="flex size-9 items-center justify-center rounded-full hover:bg-surface-4">
            {muted ? <VolumeX className="size-4" /> : <Volume2 className="size-4" />}
          </button>
          <span className="font-mono text-xs text-fg-2">
            {formatClock(time)} <span className="text-fg-4">/ {formatClock(duration)}</span>
          </span>
          <button type="button"
            onClick={() => void mutate(() => studio.roomCuts(id, [...project.cuts_ms, Math.round(time * 1000)]))}
            disabled={time <= 0.05 || time >= duration - 0.05}
            className="mx-auto flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold hover:bg-surface-4 disabled:opacity-40">
            <Scissors className="size-3.5" /> {r.cutHere}
          </button>
        </div>
      </main>
    </div>
  );
}

function Frame({ aspect, label, height, children }: { aspect: string; label: string | null; height: string; children: React.ReactNode }) {
  return (
    <div className="relative max-w-full overflow-hidden rounded-2xl bg-black" style={{ aspectRatio: aspect, height }}>
      {children}
      {label && (
        <span className="pointer-events-none absolute right-2 top-2 -skew-x-6 bg-lime px-2 py-0.5 text-xs font-black uppercase italic text-ink">{label}</span>
      )}
    </div>
  );
}

function Popover({ onClose, children }: { onClose: () => void; children: React.ReactNode }) {
  return (
    <>
      <button type="button" aria-label="close" className="fixed inset-0 z-30 cursor-default" onClick={onClose} />
      <div className="absolute right-0 top-9 z-40 w-72 rounded-2xl border border-line bg-surface-3 p-2 shadow-2xl">{children}</div>
    </>
  );
}

function StatusDot({ status }: { status?: string }) {
  if (status === "completed") return <span className="size-2 rounded-full bg-success" />;
  if (status === "failed" || status === "canceled") return <span className="size-2 rounded-full bg-danger" />;
  if (status === "awaiting_approval") return <span className="size-2 rounded-full bg-warning" />;
  return <Loader2 className="size-3 animate-spin text-fg-3" />;
}

/** Línea de tiempo: regla, ediciones (y el tramo nuevo, que se arrastra y se estira) y la pista del video. */
function Timeline({
  project,
  time,
  draft,
  activeEdit,
  onSeek,
  onDraft,
  onSelect,
  onHide,
  onRemoveCut,
}: {
  project: RoomProject;
  time: number;
  draft: Range | null;
  activeEdit: string | null;
  onSeek: (seconds: number) => void;
  onDraft?: (range: Range) => void;
  onSelect: (e: RoomEdit) => void;
  onHide: (e: RoomEdit) => void;
  onRemoveCut: (cut: number) => void;
}) {
  const { t } = useI18n();
  const r = t.editingRoom;
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const duration = project.media.duration || 1;
  const total = Math.round(duration * 1000);
  const pct = (msValue: number) => `${(msValue / total) * 100}%`;

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const toMs = (clientX: number) => {
    const rect = box.current!.getBoundingClientRect();
    return Math.round(Math.min(Math.max(0, (clientX - rect.left) / rect.width), 1) * total);
  };

  function drag(mode: "move" | "start" | "end", e: React.PointerEvent) {
    if (!draft || !onDraft) return;
    e.preventDefault();
    e.stopPropagation();
    const origin = toMs(e.clientX);
    const base = { ...draft };
    const move = (ev: PointerEvent) => {
      const delta = toMs(ev.clientX) - origin;
      if (mode === "move") {
        const len = base.end - base.start;
        const start = Math.min(Math.max(0, base.start + delta), total - len);
        onDraft({ start, end: start + len });
      } else if (mode === "start") {
        onDraft({ start: Math.min(Math.max(0, base.start + delta), base.end - 500), end: base.end });
      } else {
        onDraft({ start: base.start, end: Math.max(Math.min(total, base.end + delta), base.start + 500) });
      }
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  }

  const strip = project.media.strip;
  const tile = strip ? (strip.interval / duration) * width : 0;
  const step = duration > 120 ? 30 : duration > 40 ? 10 : duration > 12 ? 2 : 1;

  return (
    <div className="select-none rounded-2xl bg-surface-2 p-2">
      <div ref={box} className="relative" onPointerDown={(e) => onSeek(toMs(e.clientX) / 1000)}>
        {/* Regla */}
        <div className="relative h-5 text-[10px] text-fg-3">
          {Array.from({ length: Math.floor(duration / step) + 1 }, (_, i) => (
            <span key={i} className="absolute top-0 -translate-x-1/2" style={{ left: pct(i * step * 1000) }}>{formatClock(i * step).slice(0, 5)}</span>
          ))}
        </div>
        {/* Ediciones */}
        <div className="relative h-11">
          {project.edits.map((e) => {
            const Icon = e.tool ? TOOL_ICON[e.tool] : History;
            const v = selectedVersion(e);
            return (
              <div key={e.id} onPointerDown={(ev) => ev.stopPropagation()}
                className={clsx("absolute top-1 flex h-9 items-center overflow-hidden rounded-lg bg-white text-[11px] font-semibold text-black",
                  activeEdit === e.id && "ring-2 ring-lime", e.hidden && "opacity-40")}
                style={{ left: pct(e.start_ms), width: pct(e.end_ms - e.start_ms) }}>
                <button type="button" onClick={() => onSelect(e)} className="flex h-full min-w-0 flex-1 items-center gap-1 px-2 text-left">
                  <Icon className="size-3 shrink-0" />
                  <span className="truncate">{e.tool ? r.tools[e.tool] : e.label}</span>
                  <span className="ml-auto shrink-0"><StatusDot status={v?.status} /></span>
                </button>
                <button type="button" aria-label={e.hidden ? r.show : r.hide} onClick={() => onHide(e)} className="shrink-0 px-1.5">
                  {e.hidden ? <EyeOff className="size-3" /> : <Eye className="size-3" />}
                </button>
              </div>
            );
          })}
          {draft && (
            <div className="absolute top-1 flex h-9 items-center justify-center rounded-lg border-2 border-lime bg-lime/15 text-[11px] font-semibold text-lime"
              style={{ left: pct(draft.start), width: pct(draft.end - draft.start) }}
              onPointerDown={(e) => drag("move", e)}>
              <span className="absolute inset-y-0 left-0 w-2 cursor-ew-resize bg-lime" onPointerDown={(e) => drag("start", e)} />
              {((draft.end - draft.start) / 1000).toFixed(1)} s
              <span className="absolute inset-y-0 right-0 w-2 cursor-ew-resize bg-lime" onPointerDown={(e) => drag("end", e)} />
            </div>
          )}
        </div>
        {/* Pista del video: miniaturas y cortes de escena */}
        <div className="relative mt-1 h-12 overflow-hidden rounded-lg bg-surface-4">
          {strip &&
            Array.from({ length: strip.count }, (_, i) => (
              <div key={i} className="absolute inset-y-0 bg-no-repeat"
                style={{ left: i * tile, width: tile, backgroundImage: `url(${studio.roomStrip(project.id)})`,
                  backgroundSize: `${strip.count * tile}px 100%`, backgroundPosition: `${-i * tile}px 0` }} />
            ))}
          {project.cuts_ms.map((c) => (
            <button key={c} type="button" title={r.removeCut} aria-label={r.removeCut}
              onPointerDown={(e) => e.stopPropagation()} onClick={() => onRemoveCut(c)}
              className="group absolute inset-y-0 w-3 -translate-x-1/2" style={{ left: pct(c) }}>
              <span className="mx-auto block h-full w-0.5 bg-white group-hover:bg-danger" />
              <X className="absolute left-1/2 top-0.5 hidden size-3 -translate-x-1/2 rounded-full bg-danger text-white group-hover:block" />
            </button>
          ))}
        </div>
        {/* Cursor */}
        <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-white" style={{ left: pct(time * 1000) }} />
      </div>
    </div>
  );
}

/** Una edición ya hecha: su tramo, sus versiones (elegir la que se exporta), ocultar, igualar color y quitar. */
function EditPanel({
  edit,
  onBack,
  onPatch,
  onRemove,
  onNewVersion,
}: {
  edit: RoomEdit;
  onBack: () => void;
  onPatch: (body: { selected?: string; hidden?: boolean; match_color?: boolean }) => void;
  onRemove: () => void;
  onNewVersion: () => void;
}) {
  const { t } = useI18n();
  const r = t.editingRoom;
  const Icon = edit.tool ? TOOL_ICON[edit.tool] : History;
  return (
    <div className="flex flex-col gap-3">
      <div className="rounded-3xl bg-surface-2 p-4">
        <button type="button" onClick={onBack} className="mb-2 flex items-center gap-1 rounded-lg bg-surface-4 px-2 py-1 text-xs hover:bg-surface-5">
          <ChevronLeft className="size-3.5" /> {r.change}
        </button>
        <p className="text-xl font-black uppercase text-lime">{edit.tool ? r.tools[edit.tool] : edit.label}</p>
        {edit.tool && <p className="text-xs text-fg-3">{r.toolHints[edit.tool]}</p>}
      </div>
      <div className="rounded-2xl bg-surface-2 p-3">
        <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
          <Icon className="size-4" /> {edit.tool ? r.tools[edit.tool] : edit.label}
          <span className="text-xs font-normal text-fg-3">{((edit.end_ms - edit.start_ms) / 1000).toFixed(1)} s</span>
          <span className="ml-auto flex gap-1">
            <button type="button" aria-label={r.removeEdit} title={r.removeEdit} onClick={onRemove} className="rounded-md p-1 text-fg-3 hover:text-danger">
              <Trash2 className="size-4" />
            </button>
            <button type="button" aria-label={edit.hidden ? r.show : r.hide} onClick={() => onPatch({ hidden: !edit.hidden })} className="rounded-md p-1 text-fg-3 hover:text-fg">
              {edit.hidden ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
            </button>
          </span>
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <span className="rounded-lg bg-surface-4 px-2 py-1.5 text-fg-3">{r.start} <b className="float-right text-fg">{formatClock(edit.start_ms / 1000)}</b></span>
          <span className="rounded-lg bg-surface-4 px-2 py-1.5 text-fg-3">{r.end} <b className="float-right text-fg">{formatClock(edit.end_ms / 1000)}</b></span>
        </div>
      </div>
      <div className="rounded-2xl bg-surface-2 p-3">
        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-fg-3">{r.versions}</p>
        {edit.versions.map((v, i) => (
          <label key={v.generation_id} className="flex cursor-pointer items-center gap-2 rounded-lg p-1.5 text-sm hover:bg-surface-4">
            <input type="radio" name={`v-${edit.id}`} checked={edit.selected === v.generation_id}
              disabled={v.status !== "completed"} onChange={() => onPatch({ selected: v.generation_id })} />
            <span className="font-semibold">V{i + 1}</span>
            <StatusDot status={v.status} />
            {v.status === "awaiting_approval" && (
              <Link href="/history" className="text-xs text-warning underline">{r.approve}</Link>
            )}
            {v.status === "failed" && <span className="truncate text-xs text-danger" title={v.error ?? ""}>{v.error ?? r.failed}</span>}
            {v.cost_usd != null && <span className="ml-auto text-xs text-fg-3">{formatUsd(v.cost_usd)}</span>}
          </label>
        ))}
        <label className="mt-2 flex items-center gap-2 text-xs text-fg-2">
          <input type="checkbox" checked={edit.match_color} onChange={(e) => onPatch({ match_color: e.target.checked })} /> {r.matchColor}
        </label>
      </div>
      {edit.tool && (
        <button type="button" onClick={onNewVersion} className="rounded-2xl bg-surface-4 py-3 text-sm font-semibold hover:bg-surface-5">
          {r.newVersion}
        </button>
      )}
    </div>
  );
}
