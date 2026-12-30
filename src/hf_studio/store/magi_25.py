"""MAGI-2.5 (Sand AI, 2026-12-29) en APIMart. Higgsfield aún no lo abre (su `/estimate` responde `model_blocked`).

Fuente (revisada el 2026-12-30): https://docs.apimart.ai/en/api-reference/videos/magi-2.5/generation.md. `magi-2.5` en
`POST /v1/videos/generations`: prompt obligatorio en todos los modos (hasta 15000), `duration` 4 a 30 s, siempre 1080p,
`generate_audio` y `seed`. Imagen a video con `image_urls` (inicio y, si se quiere, final) y sin 21:9; referencias con
`omni_reference_task_type: reference` y hasta 50 imágenes, 10 videos y 10 audios (30 s en total de cada uno).
Tabla pública: `magi-2.5|default` 0,08 USD por segundo generado y, a diferencia de MAGI-2, también cobra los videos de
referencia: `magi-2.5|input:video:1080P` 0,05 por segundo, cada clip redondeado al segundo más cercano.

Sin ruta: KIE (https://docs.kie.ai/market/magi-2-5/text-to-video.md) ya lo documenta, pero el 2026-12-30 su tabla de
precios no lo incluía. Al añadirla, ojo: también cobra los videos de referencia y sus modos son `magi-2-5/<modo>`.
"""

from __future__ import annotations

import math
from typing import Any

from ..providers.routes import Route, Spec, per_second, unsupported, video_seconds
from ._common import choice, model, prompt, url, urls

NAME = "magi-2.5"
DOCS = "https://docs.apimart.ai/en/api-reference/videos/magi-2.5/generation"
RATIOS = ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16"]
FRAME_RATIOS = [r for r in RATIOS if r != "21:9"]
MAX_INPUT = 30  # segundos en total de videos de referencia
T2V, I2V, R2V = (f"sand/magi-2.5/{m}" for m in ("text-to-video", "image-to-video", "reference-to-video"))


def _models() -> list[dict[str, Any]]:
    common = {
        "prompt": prompt(15000, "Scene, action, camera and sound; put dialogue in quotation marks."),
        "duration": {"type": "integer", "minimum": 4, "maximum": 30, "default": 5,
                     "description": "Length in seconds (4 to 30)."},
        "resolution": choice(["1080p"], "1080p", "Output resolution."),
        "generate_audio": {"type": "boolean", "default": True,
                           "description": "Dialogue, effects and ambient sound."},
        "seed": {"type": "integer", "minimum": 0, "maximum": 2147483647,
                 "description": "Fixed seed for more similar results."},
    }  # fmt: skip
    ratio = {"aspect_ratio": choice(RATIOS, "16:9", "Output aspect ratio.")}
    note = "Runs on APIMart. $0.08 per second of video, always 1080p, with sound at no extra cost."
    entries = (
        (T2V, "Text to video", ["text-to-video"], ratio, [], [note]),
        (I2V, "Image to video", ["image-to-video", "first-last-frame"], {
            "image_url": url("First frame."), "end_image_url": url("Optional last frame."),
            "aspect_ratio": choice(["auto", *FRAME_RATIOS], "auto",
                                   "auto picks the supported ratio closest to the first frame."),
        }, ["image_url"], [note]),
        (R2V, "Reference to video", ["reference-to-video", "image-references", "video-input", "audio-input"], {
            "image_urls": urls(0, 50, "Up to 50 reference images."),
            "video_urls": urls(0, 10, "Up to 10 reference videos, 2 to 30 s each and 30 s in total."),
            "audio_urls": urls(0, 10, "Up to 10 reference audio clips, 2 to 30 s each and 30 s in total."),
            **ratio,
        }, [], [note, "Give at least one reference. Reference videos also cost $0.05 per second."]),
    )  # fmt: skip
    return [
        model(
            mid, name="MAGI-2.5", workflow=workflow, family="magi-2-5", output="video", capabilities=caps,
            properties={**common, **extra}, required=["prompt", *required], docs_url=DOCS, notes=notes,
            summary=f"{workflow} with Sand AI's MAGI-2.5: 1080p clips of 4 to 30 s with synced sound.",
        )
        for mid, workflow, caps, extra, required, notes in entries
    ]  # fmt: skip


MODELS = _models()


def _frames(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    frames = [out.pop("image_url"), out.pop("end_image_url", None)]
    return {**out, "image_urls": [f for f in frames if f]}


def _references(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    media = ("image_urls", "video_urls", "audio_urls")
    if not any(source.get(k) for k in media):
        raise unsupported("apimart", "MAGI-2.5 needs at least one reference image, video or audio clip")
    out = {k: v for k, v in out.items() if k not in media or v}
    return {**out, "omni_reference_task_type": "reference"}


def _price(i: dict[str, Any], h: dict[str, Any], p: dict[str, float]) -> float | None:
    base = per_second(p, f"{NAME}|default", i.get("duration", 5))
    clips = len(i.get("video_urls") or [])
    if base is None or not clips:
        return base
    given = video_seconds(h)
    if given is None:
        return None
    # Cada clip se redondea aparte y aquí solo llega la suma: con varios se cotiza el máximo posible.
    billed = math.floor(given + 0.5) if clips == 1 else math.floor(given + 0.5 * clips)
    extra = per_second(p, f"{NAME}|input:video:1080P", billed)
    return None if extra is None else round(base + extra, 4)


def _input_seconds(_: dict[str, Any], hints: dict[str, Any]) -> None:
    if (video_seconds(hints) or 0) > MAX_INPUT:
        raise unsupported("apimart", f"MAGI-2.5 takes at most {MAX_INPUT} s of reference video in total")


def apimart() -> dict[str, Route]:
    keep = ("prompt", "duration", "resolution", "aspect_ratio", "generate_audio", "seed")
    specs = {
        T2V: Spec("apimart", NAME, keep=keep),
        I2V: Spec("apimart", NAME, keep=(*keep, "image_url", "end_image_url"), build=_frames,
                  convert={"aspect_ratio": lambda v: None if v == "auto" else v}),
        R2V: Spec("apimart", NAME, keep=(*keep, "image_urls", "video_urls", "audio_urls"), build=_references),
    }  # fmt: skip
    return {
        mid: Route("apimart", NAME, spec, _price, check=_input_seconds if mid == R2V else None)
        for mid, spec in specs.items()
    }
