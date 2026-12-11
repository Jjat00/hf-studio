"""Editing Room: editar tramos de un video propio con IA y volver a montarlo (réplica del Editing Room de Higgsfield).

Un proyecto guarda el video de origen (`storage/editing-room/<id>/source.mp4`), sus cortes de escena y una lista
de ediciones. Cada edición cubre un tramo [start, end] y tiene versiones: cada versión es una generación normal
del catálogo (Seedance 2.5 Flash video edit, Kling 4.0 Flash video edit, Genjutsu…) sobre el recorte del tramo,
que se sube como entrada (`video_url`). Las rutas viven en `api.py` (`/v1/editing-room/...`).

Exportar es el modelo local y gratis `hf-studio/editing-room-export` (proveedor interno `editing-room`): recibe el
origen, las versiones elegidas y su tramo, y en una sola pasada de ffmpeg:

- ajusta cada versión a la duración exacta de su tramo (los modelos devuelven 3,71 s por 4 s, o 5,04 por 5) y la
  escala para cubrir el cuadro del origen;
- iguala su color al del tramo original si se pide (ángulo y cámara: los modelos de edición re-renderizan el tono);
- con una máscara (el pincel), toma de la versión solo esa zona, con borde difuminado, sobre el original;
- une los tramos con el resto del original, cuadro a cuadro, y pone el audio original de principio a fin
  (normalizado a -14 LUFS si se pide: las grabaciones de webcam suelen quedar en -27);
- `view: split` apila el original y el resultado para compararlos.
"""

from __future__ import annotations

import asyncio
import hashlib
import itertools
import json
import logging
import math
import os
import re
import shutil
import uuid
from fractions import Fraction
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field, ValidationError, model_validator

from .audio import guarded
from .config import Settings
from .katana_analysis import AnalysisError, Probe, _exec, _sig_size, detect_cuts, frame_signals, probe
from .media import cached_source
from .space_tools import EDITING_ROOM_PROVIDER, BackgroundProvider

log = logging.getLogger("hf_studio.editing_room")

EXPORT_MODEL = "hf-studio/editing-room-export"
MAX_SECONDS = 300.0  # Higgsfield admite 10 min; aquí 5 hasta trocear el análisis de cortes
MIN_EDIT_SECONDS = 2.0  # como el Editing Room de Higgsfield
MAX_EDIT_SECONDS = 30.0
MAX_EDITS = 100
MAX_CUTS = 500
LOUDNESS_LUFS = -14.0
_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_URI = {"type": "string", "format": "uri"}


class EditingRoomError(Exception):
    pass


# --- Archivos del proyecto -------------------------------------------------------------------------------


def folder(storage_dir: str | Path, project_id: str) -> Path:
    if not _ID.match(project_id):
        raise ValueError("invalid project id")
    return Path(storage_dir) / "editing-room" / project_id


def remove(storage_dir: str | Path, project_id: str) -> None:
    shutil.rmtree(folder(storage_dir, project_id), ignore_errors=True)


def segment_path(storage_dir: str | Path, project_id: str, start_ms: int, end_ms: int) -> Path:
    return folder(storage_dir, project_id) / "segments" / f"{int(start_ms)}-{int(end_ms)}.mp4"


async def cut_segment(source: Path, start: float, end: float, dest: Path) -> None:
    """Recorta [start, end] del origen con precisión de cuadro (recodifica) y con su audio."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(
        f"{dest.stem}.{uuid.uuid4().hex}.part.mp4"
    )  # temporal propio: dos cortes no se pisan
    code, _, err = await _exec(
        "ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", *guarded(str(source)), "-t", f"{end - start:.3f}",
        "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp),
        timeout=300,
    )  # fmt: skip
    if code != 0 or not tmp.is_file():
        tmp.unlink(missing_ok=True)
        raise EditingRoomError(f"Could not cut that range: {err.decode(errors='replace')[-300:]}")
    tmp.replace(dest)  # atómico; si otro corte del mismo tramo ganó, el contenido es el mismo


def seed_source_cache(storage_dir: str | Path, url: str, local: Path) -> None:
    """Deja la copia local del original en la caché de `media.cached_source` bajo su URL: exportar no vuelve a
    descargarlo y no falla si esa URL caduca (una salida de generación de un proveedor)."""
    if not local.is_file():
        return
    folder = Path(storage_dir) / "sources"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / hashlib.sha256(url.encode()).hexdigest()
    if path.is_file():
        return
    tmp = folder / f"{path.name}.{uuid.uuid4().hex}.part"
    try:
        try:
            os.link(local, tmp)
        except OSError:
            shutil.copyfile(local, tmp)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


async def _decode_cfr(path: Path, p: Probe, fps: Fraction) -> np.ndarray:
    """Cuadros en gris a 96 px y a fps constante: con fps variable (celulares, capturas) el índice de un cuadro
    no da su tiempo; normalizado, el cuadro i está en i / fps."""
    w, h = _sig_size(p)
    code, out, err = await _exec(
        "ffmpeg", "-v", "error", *guarded(str(path)), "-map", "0:v:0",
        "-vf", f"fps={fps.numerator}/{fps.denominator},scale={w}:{h}:flags=area,format=gray",
        "-f", "rawvideo", "-",
        timeout=600,
    )  # fmt: skip
    if code != 0:
        raise EditingRoomError(f"ffmpeg could not decode the video: {err.decode(errors='replace')[-300:]}")
    n = len(out) // (w * h)
    if n < 2:
        raise EditingRoomError("The video has too few frames")
    return np.frombuffer(out[: n * w * h], dtype=np.uint8).reshape(n, h, w).astype(np.float32) / 255.0


async def analyze(source: Path, autocut: bool = True) -> dict:
    """Medidas del origen y, con `autocut`, los cortes de escena en ms (el detector de Katana)."""
    try:
        p = await probe(str(source), max_seconds=MAX_SECONDS, what="Editing Room")
    except AnalysisError as exc:
        raise EditingRoomError(str(exc)) from None
    cuts_ms: list[int] = []
    if autocut:
        fps = output_fps(p)
        frames = await _decode_cfr(source, p, fps)
        sig = await asyncio.to_thread(frame_signals, frames)
        cuts_ms = [round(i / float(fps) * 1000) for i in detect_cuts(sig, float(fps))]
    return {
        "width": p.width,
        "height": p.height,
        "fps": p.fps,
        "duration": p.duration,
        "has_audio": p.has_audio,
        "cuts_ms": cuts_ms,
    }


STRIP_NAME = "strip.jpg"
STRIP_MAX = 60  # miniaturas de la tira (una cada `interval` s)
STRIP_HEIGHT = 72


async def make_strip(source: Path, duration: float) -> dict | None:
    """Tira de miniaturas para la línea de tiempo: una imagen con `count` cuadros, uno cada `interval` s. Si
    falla, el proyecto sigue sin ella (la UI muestra la pista vacía)."""
    interval = max(1.0, duration / STRIP_MAX)
    count = max(1, math.ceil(duration / interval))
    dest = source.with_name(STRIP_NAME)
    tmp = source.with_name(f"strip.{uuid.uuid4().hex}.jpg")
    try:
        code, _, err = await _exec(
            "ffmpeg", "-y", "-v", "error", *guarded(str(source)), "-map", "0:v:0",
            "-vf", f"fps=1/{interval:.4f},scale=-2:{STRIP_HEIGHT},tile={count}x1", "-frames:v", "1", "-q:v", "4",
            str(tmp),
            timeout=300,
        )  # fmt: skip
        if code != 0 or not tmp.is_file():
            log.warning("Editing Room: sin tira de miniaturas (%s)", err.decode(errors="replace")[-200:])
            return None
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
    return {"count": count, "interval": round(interval, 4)}


def scenes(duration: float, cuts_ms: list[int]) -> list[dict]:
    """Las escenas que delimitan los cortes: [{start, end}] en segundos."""
    bounds = [0.0, *(c / 1000 for c in sorted(cuts_ms)), duration]
    return [{"start": round(a, 3), "end": round(b, 3)} for a, b in itertools.pairwise(bounds) if b > a]


def check_cuts(cuts_ms: list[int], duration: float) -> list[int]:
    clean = sorted({int(c) for c in cuts_ms})
    if len(clean) > MAX_CUTS:
        raise EditingRoomError(f"At most {MAX_CUTS} cuts")
    if any(c <= 0 or c >= duration * 1000 for c in clean):
        raise EditingRoomError("Every cut must fall inside the video")
    return clean


def check_range(start_ms: int, end_ms: int, duration: float) -> None:
    length = (end_ms - start_ms) / 1000
    if start_ms < 0 or end_ms > round(duration * 1000) + 1:
        raise EditingRoomError("The range must fall inside the video")
    if length < MIN_EDIT_SECONDS:
        raise EditingRoomError(f"A range lasts at least {MIN_EDIT_SECONDS:.0f} s")
    if length > MAX_EDIT_SECONDS:
        raise EditingRoomError(f"A range lasts at most {MAX_EDIT_SECONDS:.0f} s")


def overlaps(edits: list[dict], start_ms: int, end_ms: int, skip: str | None = None) -> dict | None:
    """La edición que ya ocupa parte de ese tramo (o None)."""
    for e in edits:
        if e["id"] != skip and start_ms < e["end_ms"] and e["start_ms"] < end_ms:
            return e
    return None


# --- Exportar: modelo local del catálogo -----------------------------------------------------------------


class Mask(BaseModel):
    """Zona del pincel en fracciones del cuadro (0..1), con borde difuminado hacia dentro. Solo esa zona sale de
    la versión editada; no debe tocar una cara que habla (los labios de la versión no van al tiempo del audio)."""

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)
    feather: float = Field(0.03, ge=0, le=0.2, description="Borde difuminado, en fracción del ancho")


class ExportEdit(BaseModel):
    source: int = Field(ge=0, description="Posición de la versión en video_urls")
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    match_color: bool = False
    mask: Mask | None = None

    @model_validator(mode="after")
    def _order(self) -> ExportEdit:
        if self.end - self.start < 0.5:
            raise ValueError("an edit lasts at least 0.5 s")
        return self


class ExportArgs(BaseModel):
    source_url: str
    video_urls: list[str] = Field(default_factory=list, max_length=MAX_EDITS)
    edits: list[ExportEdit] = Field(default_factory=list, max_length=MAX_EDITS)
    view: Literal["final", "split"] = "final"
    normalize_audio: bool = True


def _export_schema() -> dict:
    edit = ExportEdit.model_json_schema()
    defs = edit.pop("$defs", {})
    return {
        "type": "object",
        "required": ["source_url"],
        "$defs": defs,
        "properties": {
            "source_url": {**_URI, "title": "Source video"},
            "video_urls": {"type": "array", "items": _URI, "maxItems": MAX_EDITS, "title": "Edited versions"},
            "edits": {"type": "array", "items": edit, "maxItems": MAX_EDITS, "title": "Edits"},
            "view": {"type": "string", "enum": ["final", "split"], "default": "final", "title": "View"},
            "normalize_audio": {"type": "boolean", "default": True, "title": "Normalize audio to -14 LUFS"},
        },
    }


EXPORT_NODE = {
    "id": EXPORT_MODEL,
    "title": "Editing Room Export — Video assembly API",
    "summary": (
        "Puts the edited ranges of an Editing Room project back into the source video: retimes and scales each "
        "version to its range, optionally matches its colour or keeps only a brushed area, and keeps the source "
        "audio throughout."
    ),
    "workflow": "Editing Room",
    "family": "HF Studio",
    "output": "video",
    "capabilities": ["editing-room", "studio-tool"],
    "notes": [
        "Local and free: runs ffmpeg inside HF Studio.",
        "edits[].source is the position of the version in video_urls; start and end are seconds of the source.",
        "POST /v1/editing-room/projects/{id}/export builds this input from a project.",
    ],
    "docs_url": "",
    "input_schema": _export_schema(),
}


def is_export(model_id: str | None) -> bool:
    return model_id == EXPORT_MODEL


def export_problem(arguments: dict) -> str | None:
    """Lo que impide exportar esta entrada (o None). Se comprueba al cotizar."""
    try:
        args = ExportArgs.model_validate(arguments)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first.get("loc", ()))
        return f"Invalid export input ({where}): {first.get('msg')}"
    last = 0.0
    for i, e in enumerate(sorted(args.edits, key=lambda e: e.start)):
        if e.source >= len(args.video_urls):
            return f"Edit {i + 1} uses version {e.source + 1} but only {len(args.video_urls)} are given"
        if e.start < last - 1e-6:
            return "Edits overlap"
        last = e.end
    return None


def output_fps(p: Probe) -> Fraction:
    """El fps de salida: el del origen, redondeado si es casi entero (Camo graba a 30,004)."""
    fps = Fraction(p.fps)
    near = round(fps)
    if near and abs(float(fps) - near) < 0.05:
        return Fraction(near)
    return fps.limit_denominator(1001)


async def _rgb_stats(path: str, start: float | None = None, length: float | None = None) -> tuple[list, list]:
    """Media y desviación por canal RGB (4 cuadros por segundo a 320 px)."""
    seek = ["-ss", f"{start:.3f}"] if start is not None else []
    span = ["-t", f"{length:.3f}"] if length is not None else []
    code, out, err = await _exec(
        "ffmpeg", "-v", "error", *seek, *guarded(path), *span, "-map", "0:v:0",
        "-vf", "fps=4,scale=320:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        timeout=300,
    )  # fmt: skip
    if code != 0 or not out:
        raise EditingRoomError(f"Could not measure the colour: {err.decode(errors='replace')[-200:]}")
    px = np.frombuffer(out, dtype=np.uint8).reshape(-1, 3).astype(np.float64)
    return px.mean(0).tolist(), px.std(0).tolist()


def colour_lut(source: tuple[list, list], clip: tuple[list, list]) -> str:
    """`lutrgb` que lleva la media y la desviación de cada canal del clip a las del tramo original."""
    (ms, ss), (mc, sc) = source, clip
    parts = []
    for i, c in enumerate("rgb"):
        gain = ss[i] / max(sc[i], 1e-3)
        parts.append(f"{c}='clip((val-{mc[i]:.3f})*{gain:.4f}+{ms[i]:.3f},0,255)'")
    return "lutrgb=" + ":".join(parts)


# Cómo pasarle a ffmpeg un grafo guardado en un archivo: `-/filter_complex` desde la 7.0 (la 8 quitó
# `-filter_complex_script`), `-filter_complex_script` antes. Se prueba la forma nueva y se recuerda la que sirvió.
_GRAPH_FROM_FILE = [True]


def _graph_file(script: Path) -> tuple[str, str]:
    return (
        ("-/filter_complex", str(script)) if _GRAPH_FROM_FILE[0] else ("-filter_complex_script", str(script))
    )


def _unknown_graph_option(err: bytes) -> bool:
    text = err.decode(errors="replace")
    return "Unrecognized option" in text and "filter_complex" in text


async def _loudnorm(path: str) -> str | None:
    """Primera pasada de loudnorm sobre el audio del origen; devuelve el filtro lineal de la segunda."""
    target = f"I={LOUDNESS_LUFS:.0f}:TP=-1.5:LRA=11"
    code, _, err = await _exec(
        "ffmpeg", "-hide_banner", *guarded(path), "-map", "0:a:0", "-af", f"loudnorm={target}:print_format=json",
        "-f", "null", "-",
        timeout=600,
    )  # fmt: skip
    text = err.decode(errors="replace")
    try:
        # ffmpeg 7+ escribe más líneas después del JSON (estadísticas finales): leer solo el objeto.
        m, _ = json.JSONDecoder().raw_decode(text, text.rindex("{"))
        measured = (
            f"measured_I={float(m['input_i']):.2f}:measured_TP={float(m['input_tp']):.2f}:"
            f"measured_LRA={float(m['input_lra']):.2f}:measured_thresh={float(m['input_thresh']):.2f}:"
            f"offset={float(m['target_offset']):.2f}"
        )
    except (ValueError, KeyError):
        log.warning("Editing Room: no se pudo medir la sonoridad (%s)", text[-200:])
        return None
    if code != 0 or not math.isfinite(float(m["input_i"])):
        return None  # silencio: nada que normalizar
    return f"loudnorm={target}:{measured}:linear=true"


class EditingRoomJobs(BackgroundProvider):
    """Proveedor interno del worker: exporta un proyecto del Editing Room con ffmpeg."""

    name = EDITING_ROOM_PROVIDER
    title = "Editing Room (local)"
    blurb = "Puts edited ranges back into the source video"
    work_name = "editing-room-work"

    def __init__(
        self, settings: Settings, transport=None, plain=None, slots: asyncio.Semaphore | None = None
    ):
        super().__init__(settings, transport, plain)
        self.slots = slots or asyncio.Semaphore(1)

    def accepts(self, model: str) -> bool:
        return is_export(model)

    async def _local(self, url: str) -> str:
        path = await cached_source(url, Path(self.settings.storage_dir), self.download_client,
                                   self.settings.max_upload_bytes)  # fmt: skip
        if path is None:
            raise EditingRoomError("A video of the project could not be read")
        return path

    async def produce(self, folder: Path, model: str, arguments: dict) -> tuple[str, str, str]:
        problem = export_problem(arguments)
        if problem:
            raise EditingRoomError(problem)
        args = ExportArgs.model_validate(arguments)
        source = await self._local(args.source_url)
        try:
            p = await probe(source, max_seconds=MAX_SECONDS, what="Editing Room")
        except AnalysisError as exc:
            raise EditingRoomError(str(exc)) from None
        out = folder / "0-video.mp4"
        async with self.slots:
            await self._render(folder, source, p, args, out)
        return "video", out.name, "video/mp4"

    async def _render(self, folder: Path, source: str, p: Probe, args: ExportArgs, out: Path) -> None:
        fps = output_fps(p)
        W, H = p.width - p.width % 2, p.height - p.height % 2
        total = round(p.duration * fps)  # cuadros del resultado
        edits = sorted((e for e in args.edits if e.start < p.duration), key=lambda e: e.start)
        inputs: list[str] = guarded(source)
        graph: list[str] = []
        pieces: list[str] = []
        clips: dict[int, int] = {}  # versión -> índice de entrada de ffmpeg
        # Copias del origen: un hueco antes de cada edición y otro al final, el original bajo cada máscara y el
        # de la vista comparada. Las que no se usen van a nullsink.
        copies = len(edits) + 1 + sum(1 for e in edits if e.mask) + (1 if args.view == "split" else 0)
        base = f"fps={fps.numerator}/{fps.denominator},scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p"
        graph.append(f"[0:v:0]{base},split={copies}" + "".join(f"[s{i}]" for i in range(copies)))
        free = iter(range(copies))
        paths: dict[int, str] = {}
        cursor = 0
        for k, e in enumerate(edits):
            a = round(e.start * fps)
            b = min(round(e.end * fps), total)
            if b <= a:
                continue
            if a > cursor:
                s = next(free)
                graph.append(f"[s{s}]trim=start_frame={cursor}:end_frame={a},setpts=PTS-STARTPTS[g{k}]")
                pieces.append(f"[g{k}]")
            frames = b - a
            length = frames / fps
            url = args.video_urls[e.source]
            if e.source not in clips:
                paths[e.source] = await self._local(url)
                inputs += guarded(paths[e.source])
                clips[e.source] = len(clips) + 1
            idx, clip_path = clips[e.source], paths[e.source]
            dur = await _duration(clip_path)
            chain = [
                f"setpts=PTS*{float(length) / dur:.6f}",
                f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1",
                f"fps={fps.numerator}/{fps.denominator}",
                "format=yuv420p",
            ]
            if e.match_color:
                ref = await _rgb_stats(source, e.start, float(length))
                got = await _rgb_stats(clip_path)
                chain.insert(3, colour_lut(ref, got))
            chain += [
                "tpad=stop_mode=clone:stop_duration=2",
                f"trim=end_frame={frames}",
                "setpts=PTS-STARTPTS",
            ]
            graph.append(f"[{idx}:v:0]{','.join(chain)}[e{k}]")
            label = f"[e{k}]"
            if e.mask:
                m = e.mask
                s = next(free)
                graph.append(f"[s{s}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[o{k}]")
                # El difuminado queda DENTRO de la zona pintada: si la desborda, mezcla dos tomas que no van
                # sincronizadas (una boca junto al borde sale deformada; prueba del 2026-12-02).
                sigma = max(0.5, m.feather * W / 2)
                inset = min(round(2 * sigma), round(m.w * W) // 4, round(m.h * H) // 4) if m.feather else 0
                x, y = round(m.x * W) + inset, round(m.y * H) + inset
                w, h = max(2, round(m.w * W) - 2 * inset), max(2, round(m.h * H) - 2 * inset)
                graph.append(
                    f"color=black:s={W}x{H}:r={fps.numerator}/{fps.denominator},format=gray,"
                    f"drawbox=x={x}:y={y}:w={w}:h={h}:color=white:t=fill,gblur=sigma={sigma:.2f},"
                    f"trim=end_frame={frames},setpts=PTS-STARTPTS[m{k}]"
                )
                graph.append(f"[e{k}]format=yuva420p[ea{k}];[ea{k}][m{k}]alphamerge[em{k}]")
                graph.append(f"[o{k}][em{k}]overlay=shortest=1:format=auto,format=yuv420p[e{k}m]")
                label = f"[e{k}m]"
            pieces.append(label)
            cursor = b
        if cursor < total:
            s = next(free)
            graph.append(f"[s{s}]trim=start_frame={cursor}:end_frame={total},setpts=PTS-STARTPTS[gend]")
            pieces.append("[gend]")
        graph.append(f"{''.join(pieces)}concat=n={len(pieces)}:v=1:a=0[cat]")
        video = "[cat]"
        if args.view == "split":
            s = next(free)
            stack = "vstack" if W >= H else "hstack"
            half = f"scale=-2:{min(H, 720)}" if W >= H else f"scale=-2:{min(H, 1280)}"
            graph.append(f"[s{s}]trim=end_frame={total},setpts=PTS-STARTPTS,{half}[orig]")
            graph.append(f"[cat]{half}[edit];[orig][edit]{stack}=inputs=2[split]")
            video = "[split]"
        # Las salidas de split sin usar se descartan (ffmpeg exige consumir todas).
        for u in list(free):
            graph.append(f"[s{u}]nullsink")
        audio_map: list[str] = []
        if p.has_audio:
            norm = await _loudnorm(source) if args.normalize_audio else None
            chain = f"{norm},aresample=48000" if norm else "aresample=48000"
            graph.append(f"[0:a:0]{chain},atrim=end={total / fps:.6f}[aout]")
            audio_map = ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
        script = folder / "graph.txt"
        script.write_text(";\n".join(graph), "utf-8")
        rest = (
            "-map", video, *audio_map, "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-r", f"{fps.numerator}/{fps.denominator}", "-movflags", "+faststart", str(out),
        )  # fmt: skip
        timeout = max(600, p.duration * 20)
        code, _, err = await _exec(
            "ffmpeg", "-y", "-v", "error", *inputs, *_graph_file(script), *rest, timeout=timeout
        )
        if code != 0 and _unknown_graph_option(err):
            # El otro ffmpeg: ≥ 7 lee el grafo con `-/filter_complex` y 8 ya no tiene `-filter_complex_script`.
            _GRAPH_FROM_FILE[0] = not _GRAPH_FROM_FILE[0]
            code, _, err = await _exec(
                "ffmpeg", "-y", "-v", "error", *inputs, *_graph_file(script), *rest, timeout=timeout
            )
        script.unlink(missing_ok=True)
        if code != 0 or not out.is_file():
            raise EditingRoomError(f"Could not export the video: {err.decode(errors='replace')[-400:]}")
        log.info("Editing Room: exportado %.1f s con %d ediciones (%s)", p.duration, len(edits), args.view)


async def _duration(path: str) -> float:
    code, out, _ = await _exec(
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path, timeout=60
    )
    try:
        value = float(out.decode().strip())
    except ValueError:
        value = 0.0
    if code != 0 or value <= 0:
        raise EditingRoomError("Could not measure an edited version")
    return value
