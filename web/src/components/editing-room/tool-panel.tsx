"use client";

import clsx from "clsx";
import { ChevronLeft, ImagePlus, Info, Loader2, Sparkles, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useI18n } from "@/components/i18n-provider";
import { CostPanel, costAllowsDirectSubmit } from "@/components/studio/cost-panel";
import { approxUsd, formatUsd, studio, StudioError, type Estimate, type RoomLight, type RoomPresets, type RoomProject, type RoomTool, type RoomToolBody, type RoomToolParams } from "@/lib/studio";
import { TOOL_ICON } from "./tool-grid";

export type ToolDraft = {
  tool: RoomTool;
  range: { start: number; end: number };
  editId: string | null; // otra versión de esa edición
  params: RoomToolParams | null; // los parámetros con que se hizo (para repetirla)
};

const SEEDANCE_FLASH = "bytedance/seedance-2.5-flash/video-edit";
const MODEL_NAMES: Record<string, string> = {
  [SEEDANCE_FLASH]: "Seedance 2.5 Flash",
  "bytedance/seedance-2.5/video-edit": "Seedance 2.5",
  "kling-video/v4.0-flash/video-edit": "Kling 4.0 Flash",
  "kling-video/v4.0/video-edit": "Kling 4.0",
  "higgsfield/genjutsu/object-swap/v1.0": "Genjutsu",
};
const RESOLUTIONS: Record<string, string[]> = {
  [SEEDANCE_FLASH]: ["480p", "720p"],
  "bytedance/seedance-2.5/video-edit": ["480p", "720p", "1080p"],
  "kling-video/v4.0-flash/video-edit": ["720p"],
  "kling-video/v4.0/video-edit": ["720p", "1080p"],
  "higgsfield/genjutsu/object-swap/v1.0": ["480p", "720p", "1080p"],
};
const minSeconds = (model: string) => (model.includes("kling") ? 3 : 4);
const STATIC_TOOLS = new Set<RoomTool>(["angle", "camera_move", "relight"]);

/** Panel de una herramienta para un tramo: sus opciones, el costo (cotizado al cambiar algo) y Generar. */
export function ToolPanel({
  projectId,
  presets,
  draft,
  duration,
  onRange,
  onClose,
  onDone,
  onRefresh,
}: {
  projectId: string;
  presets: RoomPresets;
  draft: ToolDraft;
  duration: number;
  onRange: (range: { start: number; end: number }) => void;
  onClose: () => void;
  onDone: (project: RoomProject, editId: string) => void;
  onRefresh: () => void;
}) {
  const { t } = useI18n();
  const r = t.editingRoom;
  const { tool } = draft;
  const meta = presets.tools.find((x) => x.id === tool)!;
  const initial = draft.params ?? {};
  const [mode, setMode] = useState<"presets" | "custom" | "prompt">(initial.lights ? "custom" : initial.prompt && !initial.preset ? "prompt" : "presets");
  const [preset, setPreset] = useState<string | null>(initial.preset ?? null);
  const [light, setLight] = useState<RoomLight>(initial.lights?.[0] ?? { color: "#FFB25C", az: -60, el: 20, brightness: 85, diffuse: 50 });
  const [shot, setShot] = useState<"auto" | "ws" | "ms" | "cu">(initial.shot ?? "auto");
  const [prompt, setPrompt] = useState(initial.prompt ?? "");
  const [reference, setReference] = useState<string | null>(initial.reference_image_url ?? null);
  const [description, setDescription] = useState(initial.description ?? "");
  const [model, setModel] = useState(meta.default_model);
  const [resolution, setResolution] = useState((RESOLUTIONS[meta.default_model] ?? ["720p"])[0]);
  // La cotización junto con la petición que la produjo: si algo cambia, deja de valer sin borrarla a mano.
  const [quote, setQuote] = useState<{ key: string; estimate?: Estimate; error?: string } | null>(null);
  const [nonce, setNonce] = useState(0); // otra cotización para lo mismo (precio cambiado o error pasajero)
  // La Idempotency-Key de un intento se conserva mientras no se resuelva: repetir tras un error ambiguo no crea
  // otra generación. Una clave nueva solo para una intención nueva (otra entrada o otro precio aprobado).
  const attempt = useRef<{ intent: string; key: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const Icon = TOOL_ICON[tool];

  const seconds = (draft.range.end - draft.range.start) / 1000;
  const params: RoomToolParams = useMemo(() => {
    const p: RoomToolParams = { description: description.trim() || null };
    if (tool === "relight") {
      if (mode === "presets") p.preset = preset;
      else if (mode === "custom") p.lights = [light];
      else p.prompt = prompt.trim() || null;
    } else if (tool === "angle") {
      if (mode === "prompt") p.prompt = prompt.trim() || null;
      else p.preset = preset;
      p.shot = shot;
    } else if (tool === "camera_move") {
      if (mode === "prompt") p.prompt = prompt.trim() || null;
      else p.preset = preset;
    } else {
      p.prompt = prompt.trim() || null;
      p.reference_image_url = reference;
    }
    return p;
  }, [tool, mode, preset, light, shot, prompt, reference, description]);

  const missing =
    (tool === "relight" && !(params.preset || params.lights || params.prompt)) ||
    ((tool === "angle" || tool === "camera_move") && !(params.preset || params.prompt)) ||
    (tool === "location" && !(params.prompt || params.reference_image_url)) ||
    (tool === "swap_person" && !params.reference_image_url) ||
    (tool === "brush" && !params.prompt);
  const short = seconds < minSeconds(model);
  const body: RoomToolBody = useMemo(
    () => ({ tool, params, model, resolution, start_ms: draft.range.start, end_ms: draft.range.end }),
    [tool, params, model, resolution, draft.range.start, draft.range.end],
  );
  const bodyKey = JSON.stringify(body);
  const quoteKey = `${bodyKey}#${nonce}`;

  // Cotiza (gratis) cada vez que cambia algo, con una pausa para no cotizar a cada tecla.
  useEffect(() => {
    if (missing || short) return;
    let alive = true;
    const timer = setTimeout(() => {
      studio.roomToolEstimate(projectId, JSON.parse(bodyKey) as RoomToolBody).then(
        (e) => alive && setQuote({ key: quoteKey, estimate: e }),
        (e) => alive && setQuote({ key: quoteKey, error: e instanceof Error ? e.message : String(e) }),
      );
    }, 700);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [bodyKey, quoteKey, missing, short, projectId]);
  const current = quote?.key === quoteKey ? quote : null;
  const estimate = current?.estimate ?? null;
  const estError = current?.error ?? "";
  const estimating = !missing && !short && !current;

  async function upload(file: File) {
    setUploading(true);
    setError("");
    try {
      setReference((await studio.upload(file)).url);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setUploading(false);
    }
  }

  async function generate() {
    if (!estimate || estimate.usd == null) return;
    const payload = { ...body, edit_id: draft.editId ?? undefined, max_usd: estimate.usd, max_reserve_usd: estimate.reserve_usd ?? null };
    const intent = JSON.stringify(payload);
    if (attempt.current?.intent !== intent) attempt.current = { intent, key: crypto.randomUUID() };
    setBusy(true);
    setError("");
    try {
      const res = await studio.roomTool(projectId, payload, attempt.current.key);
      attempt.current = null;
      onDone(res.project, res.edit_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
      const code = e instanceof StudioError ? e.code : undefined;
      // Otro precio u otra retención: se vuelve a cotizar y hace falta un clic nuevo sobre el importe nuevo.
      if (code === "cost_changed" || code === "cost_unknown" || code === "reserve_not_approved") setNonce((n) => n + 1);
      // Tras un error sin respuesta clara, el proyecto dice si la versión llegó a crearse.
      onRefresh();
    }
  }

  const canGenerate = !busy && !missing && !short && !!estimate && estimate.usd != null && costAllowsDirectSubmit(estimate);
  const setSeconds = (which: "start" | "end", value: number) => {
    if (draft.editId || !Number.isFinite(value)) return;
    const ms = Math.round(Math.min(Math.max(0, value), duration) * 1000);
    onRange(which === "start" ? { start: Math.min(ms, draft.range.end - 500), end: draft.range.end } : { start: draft.range.start, end: Math.max(ms, draft.range.start + 500) });
  };

  return (
    <div className="flex h-full min-h-0 flex-col gap-3">
      <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto pr-1">
      <div className="rounded-3xl bg-surface-2 p-4">
        <button type="button" onClick={onClose} className="mb-2 flex items-center gap-1 rounded-lg bg-surface-4 px-2 py-1 text-xs hover:bg-surface-5">
          <ChevronLeft className="size-3.5" /> {r.change}
        </button>
        <p className="text-xl font-black uppercase text-lime">{r.tools[tool]}</p>
        <p className="text-xs text-fg-3">{r.toolHints[tool]}</p>
        {STATIC_TOOLS.has(tool) && <p className="mt-2 flex items-center gap-1 text-[11px] text-fg-3"><Info className="size-3" /> {r.staticHint}</p>}
      </div>

      <div className="rounded-2xl bg-surface-2 p-3">
        <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
          <Icon className="size-4" /> {r.tools[tool]}
          <span className="text-xs font-normal text-fg-3">{seconds.toFixed(1)} s</span>
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs">
          {(["start", "end"] as const).map((which) => (
            <label key={which} className="flex items-center justify-between rounded-lg bg-surface-4 px-2 py-1.5 text-fg-3">
              {which === "start" ? r.start : r.end}
              <input type="number" step={0.1} min={0} max={duration} disabled={!!draft.editId}
                value={(draft.range[which] / 1000).toFixed(1)} onChange={(e) => setSeconds(which, Number(e.target.value))}
                className="w-14 bg-transparent text-right font-semibold text-fg outline-none" />
            </label>
          ))}
        </div>
        {short && <p className="mt-2 text-xs text-warning">{r.rangeTooShort(minSeconds(model))}</p>}
      </div>

      {(tool === "relight" || tool === "angle" || tool === "camera_move") && (
        <div className="flex gap-1 rounded-xl bg-surface-2 p-1 text-xs">
          {(tool === "relight" ? (["presets", "custom", "prompt"] as const) : (["presets", "prompt"] as const)).map((m) => (
            <button key={m} type="button" onClick={() => setMode(m)}
              className={clsx("flex-1 rounded-lg py-1.5 font-semibold", mode === m ? "bg-surface-5 text-fg" : "text-fg-3 hover:text-fg")}>
              {m === "presets" ? r.presets : m === "custom" ? r.custom : r.prompt}
            </button>
          ))}
        </div>
      )}

      {tool === "relight" && mode === "presets" && (
        <div className="grid grid-cols-2 gap-2">
          {presets.relight.map((p) => (
            <button key={p.id} type="button" onClick={() => setPreset(p.id)}
              className={clsx("flex flex-col gap-2 rounded-xl bg-surface-2 p-2 text-left text-xs", preset === p.id ? "ring-2 ring-lime" : "hover:bg-surface-4")}>
              <LightDiagram lights={p.lights} />
              <span className="font-semibold leading-tight">{p.name}</span>
            </button>
          ))}
        </div>
      )}
      {tool === "relight" && mode === "custom" && (
        <div className="flex flex-col gap-3 rounded-2xl bg-surface-2 p-3 text-xs">
          <LightDiagram lights={[light]} />
          <label className="flex items-center justify-between">{r.color}
            <input type="color" value={light.color} onChange={(e) => setLight({ ...light, color: e.target.value.toUpperCase() })} className="h-7 w-12 rounded bg-transparent" />
          </label>
          <Slider label={r.direction} min={-180} max={180} value={light.az} unit="°" onChange={(az) => setLight({ ...light, az })} />
          <Slider label={r.height} min={-60} max={90} value={light.el} unit="°" onChange={(el) => setLight({ ...light, el })} />
          <Slider label={r.brightness} min={0} max={100} value={light.brightness} unit="%" onChange={(brightness) => setLight({ ...light, brightness })} />
          <Slider label={r.diffuse} min={0} max={100} value={light.diffuse} unit="%" onChange={(diffuse) => setLight({ ...light, diffuse })} />
        </div>
      )}
      {tool === "angle" && mode === "presets" && (
        <div className="grid grid-cols-2 gap-2">
          {presets.angles.map((a) => (
            <button key={a.id} type="button" onClick={() => setPreset(a.id)}
              className={clsx("flex flex-col items-center gap-1 rounded-xl bg-surface-2 p-2 text-xs", preset === a.id ? "ring-2 ring-lime" : "hover:bg-surface-4")}>
              <AngleDiagram azimuth={a.azimuth} elevation={a.elevation} />
              <span className="font-semibold">{a.name}</span>
            </button>
          ))}
        </div>
      )}
      {tool === "angle" && (
        <div className="flex gap-1 rounded-xl bg-surface-2 p-1 text-xs">
          <span className="px-2 py-1.5 text-fg-3">{r.shot}</span>
          {(["auto", "ws", "ms", "cu"] as const).map((s) => (
            <button key={s} type="button" onClick={() => setShot(s)}
              className={clsx("flex-1 rounded-lg py-1.5 font-semibold", shot === s ? "bg-surface-5 text-fg" : "text-fg-3 hover:text-fg")}>
              {r.shots[s]}
            </button>
          ))}
        </div>
      )}
      {tool === "camera_move" && mode === "presets" && (
        <div className="flex flex-col gap-1">
          {presets.camera_moves.map((m, i) => (
            <div key={m.id}>
              {(i === 0 || presets.camera_moves[i - 1].group !== m.group) && (
                <p className="mb-1 mt-2 px-1 text-[11px] uppercase tracking-wide text-fg-3">{m.group}</p>
              )}
              <button type="button" onClick={() => setPreset(m.id)}
                className={clsx("w-full rounded-xl bg-surface-2 p-2 text-left text-xs", preset === m.id ? "ring-2 ring-lime" : "hover:bg-surface-4")}>
                <span className="block font-semibold">{m.name}</span>
                <span className="text-fg-3">{m.description}</span>
              </button>
            </div>
          ))}
        </div>
      )}

      {(tool === "location" || tool === "swap_person") && (
        <div className="rounded-2xl bg-surface-2 p-3">
          <p className="mb-2 text-xs font-semibold">{tool === "swap_person" ? r.referencePerson : r.reference}</p>
          {reference ? (
            <div className="relative">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={reference} alt="" className="max-h-48 w-full rounded-xl object-contain" />
              <button type="button" onClick={() => setReference(null)} className="absolute right-1.5 top-1.5 flex size-6 items-center justify-center rounded-full bg-black/70">
                <X className="size-3.5" />
              </button>
            </div>
          ) : (
            <button type="button" onClick={() => fileInput.current?.click()}
              className="flex w-full flex-col items-center gap-2 rounded-xl border border-dashed border-line-2 px-3 py-5 text-xs text-fg-3 hover:bg-glass">
              {uploading ? <Loader2 className="size-5 animate-spin" /> : <ImagePlus className="size-5" />}
              {r.referenceHint}
            </button>
          )}
          {tool === "swap_person" && <p className="mt-2 text-[11px] text-fg-3">{r.referencePersonHint}</p>}
          <input ref={fileInput} type="file" accept="image/jpeg,image/png" className="hidden"
            onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void upload(f); }} />
        </div>
      )}

      {(mode === "prompt" || tool === "location" || tool === "swap_person" || tool === "brush") && (
        <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={3} maxLength={2000}
          placeholder={r.placeholders[tool]}
          className="w-full resize-y rounded-2xl bg-surface-2 p-3 text-sm outline-none placeholder:text-fg-3 focus:ring-1 focus:ring-white/20" />
      )}

      <details className="rounded-2xl bg-surface-2 p-3 text-xs">
        <summary className="cursor-pointer font-semibold text-fg-2">{r.describe}</summary>
        <p className="mt-1 text-fg-3">{r.describeHint}</p>
        <textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={3} maxLength={2000}
          className="mt-2 w-full resize-y rounded-xl bg-surface-4 p-2 outline-none" />
      </details>

      </div>
      <div className="flex shrink-0 flex-col gap-2">
      <div className="grid grid-cols-2 gap-2 text-xs">
        <label className="rounded-xl bg-surface-2 px-3 py-2 text-fg-3">{r.model}
          <select value={model} onChange={(e) => { setModel(e.target.value); setResolution((RESOLUTIONS[e.target.value] ?? ["720p"])[0]); }}
            className="mt-0.5 block w-full bg-transparent font-semibold text-fg outline-none">
            {meta.models.map((m) => <option key={m} value={m} className="bg-surface-3">{MODEL_NAMES[m] ?? m}</option>)}
          </select>
        </label>
        <label className="rounded-xl bg-surface-2 px-3 py-2 text-fg-3">{r.quality}
          <select value={resolution} onChange={(e) => setResolution(e.target.value)} className="mt-0.5 block w-full bg-transparent font-semibold text-fg outline-none">
            {(RESOLUTIONS[model] ?? ["720p"]).map((q) => <option key={q} value={q} className="bg-surface-3">{q}</option>)}
          </select>
        </label>
      </div>

      {!missing && !short && <CostPanel loading={estimating} estimate={estimate} error={estError} needsConfirm={false} />}
      {estError && (
        <button type="button" onClick={() => setNonce((n) => n + 1)} className="self-start rounded-lg bg-surface-4 px-3 py-1.5 text-xs font-semibold hover:bg-surface-5">
          {r.retryQuote}
        </button>
      )}
      {estimate?.reserve_usd ? <p className="text-[11px] text-fg-3">{r.reserve(formatUsd(estimate.reserve_usd))}</p> : null}
      {error && <p className="rounded-xl border border-danger/50 bg-danger/10 p-2 text-xs text-danger">{error}</p>}

      <button type="button" disabled={!canGenerate} onClick={() => void generate()}
        className="flex items-center justify-center gap-2 rounded-2xl bg-lime py-3.5 text-base font-bold text-ink hover:bg-lime-400 disabled:opacity-40">
        {busy ? <Loader2 className="size-5 animate-spin" /> : <Sparkles className="size-5" />}
        {draft.editId ? r.newVersion : r.generate}
        {estimate?.usd != null && <span>· {estimate.kind === "exact" ? formatUsd(estimate.usd) : approxUsd(estimate.usd)}</span>}
      </button>
      </div>
    </div>
  );
}

function Slider({ label, min, max, value, unit, onChange }: { label: string; min: number; max: number; value: number; unit: string; onChange: (v: number) => void }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="flex justify-between text-fg-3">{label}<b className="text-fg">{Math.round(value)}{unit}</b></span>
      <input type="range" min={min} max={max} value={value} onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}

/** Vista desde arriba: la persona en el centro y cada luz en su dirección (0 = frente, abajo), con su color. */
function LightDiagram({ lights }: { lights: RoomLight[] }) {
  return (
    <svg viewBox="-50 -50 100 100" className="h-16 w-full">
      <circle r="34" fill="none" stroke="rgba(255,255,255,.12)" />
      <circle r="9" fill="rgba(255,255,255,.75)" />
      {lights.map((l, i) => {
        const a = (l.az * Math.PI) / 180;
        const reach = 34 * Math.cos((Math.max(-80, Math.min(80, l.el)) * Math.PI) / 180) + 4;
        const x = Math.sin(a) * reach;
        const y = Math.cos(a) * reach;
        return (
          <g key={i}>
            <line x1={x} y1={y} x2={0} y2={0} stroke={l.color} strokeOpacity={0.5} strokeWidth={2 + (l.diffuse / 100) * 6} />
            <circle cx={x} cy={y} r={4 + (l.brightness / 100) * 4} fill={l.color} />
          </g>
        );
      })}
    </svg>
  );
}

/** Dónde queda la cámara respecto a la persona (vista desde arriba) y su altura. */
function AngleDiagram({ azimuth, elevation }: { azimuth: number; elevation: number }) {
  const a = (azimuth * Math.PI) / 180;
  const x = Math.sin(a) * 30;
  const y = Math.cos(a) * 30;
  return (
    <svg viewBox="-50 -50 100 100" className="h-14 w-full">
      <circle r="30" fill="none" stroke="rgba(255,255,255,.12)" />
      <circle r="8" fill="rgba(255,255,255,.75)" />
      <line x1={x} y1={y} x2={0} y2={0} stroke="#d1fe17" strokeOpacity={0.6} strokeWidth={2} />
      <rect x={x - 6} y={y - 4} width={12} height={8} rx={2} fill="#d1fe17" />
      {elevation !== 0 && (
        <text x={38} y={-36} fontSize={14} textAnchor="end" fill="rgba(255,255,255,.6)">{elevation > 0 ? "↑" : "↓"}{Math.abs(elevation)}°</text>
      )}
    </svg>
  );
}
