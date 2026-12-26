"""Seedance 2.6 (ByteDance, 2026-12): 720p, 1080p y 4K, de 4 a 30 s, con sonido y hasta 50 referencias.

Higgsfield todavía no la tiene en su API y KIE retiró Seedance. Fuentes (revisadas el 2026-12-18):

- APIMart `seedance-2-6`: https://docs.apimart.ai/en/api-reference/videos/seedance-2-6/generation.md. Los mismos campos
  que Seedance 2.5 Flash (`image_with_roles` para primer y último fotograma, `omni_reference_task_type` reference,
  edit o extend, `size`), más `output_format`. Hasta 30 imágenes, 10 videos y 10 audios (30 s en total de video y de
  audio). Tabla pública por segundo: `seedance-2-6|720P` 0,25272, `|1080P` 0,62208, `|4K` 1,01088 USD y con video de
  entrada 0,1512 / 0,37424 / 0,62208 por segundo de salida más entrada. Liquida por tokens: precio aproximado. Editar
  (`duration: -1`) retiene 30 s de salida. Sin borradores.
- fal.ai `bytedance/seedance-2.6/{text,image,reference}-to-video` (https://fal.ai/models/bytedance/seedance-2.6/text-to-video):
  `task` reference, editing o extension; `duration` es texto. Cobra por mil tokens (alto × ancho × segundos de salida y
  entrada × 24 / 1024): 0,0234 / 0,0256 / 0,0104 USD a 720p / 1080p / 4K y 0,0140 / 0,0154 / 0,0064 con video de
  entrada (revisado el 2026-12-26). La API de precios solo da la primera cifra; si cambia, la cotización queda desconocida. Aproximado: se
  cuentan los píxeles de 16:9, y las demás relaciones tienen casi los mismos.
No se exponen `web_search`, `return_last_frame`, `bitrate_mode`, `codec` ni la semilla (fal solo la admite con
referencias).
"""

from __future__ import annotations

from typing import Any

from ..providers.apimart_routes import _frames, _seedance_price, _seedance_reserve
from ..providers.routes import Route, Spec, unsupported, video_seconds
from ._common import choice, model, prompt, url, urls
from .seedance_flash import RATIOS, _apimart_video, _check

FAMILY = "bytedance/seedance-2.6"
NAME = "Seedance 2.6"
APIMART = "seedance-2-6"
DOCS = "https://docs.apimart.ai/en/api-reference/videos/seedance-2-6/generation"
NOTE = (
    "ByteDance's newest Seedance: 720p, 1080p or 4K, 4 to 30 s with sound, through APIMart (cheapest) or fal.ai "
    "(Higgsfield does not offer it yet)."
)
BILLING = "Billed by tokens, so the quote is approximate."
WITH_VIDEO = "With input video, the input seconds are billed too, at a lower rate."
FAL_UNIT = 0.0234  # lo que da la API de precios de fal para los tres endpoints
# USD por mil tokens en fal, sin y con video de entrada, y píxeles de un fotograma 16:9.
FAL_TOKENS = {"720p": (0.0234, 0.0140), "1080p": (0.0256, 0.0154), "4k": (0.0104, 0.0064)}
PIXELS = {"720p": 1280 * 720, "1080p": 1920 * 1080, "4k": 3840 * 2160}
MAX_FAL_FILES = 50


def _id(mode: str) -> str:
    return f"{FAMILY}/{mode}"


T2V, I2V, R2V, EDIT, EXTEND = (
    _id(m) for m in ("text-to-video", "image-to-video", "reference-to-video", "video-edit", "video-extend")
)


def _models() -> list[dict[str, Any]]:
    duration = {
        "type": "integer",
        "minimum": 4,
        "maximum": 30,
        "default": 5,
        "description": "Length in seconds.",
    }
    common = {
        "resolution": choice(["720p", "1080p", "4k"], "720p", "Output resolution."),
        "generate_audio": {
            "type": "boolean",
            "default": True,
            "description": "Generate a soundtrack (same price).",
        },
        "output_format": choice(["mp4", "mov"], "mp4", "mov keeps more color for editing."),
    }
    ratio = {"aspect_ratio": choice(RATIOS, "16:9", "Output aspect ratio.")}
    refs = {
        "image_urls": urls(1, 30, "Reference images (up to 30): characters, products, places or styles."),
        "audio_urls": urls(1, 10, "Reference audio (up to 10, 2 to 30 s each, 30 s in total)."),
    }
    cite = "What happens in the video; cite references as @Image1, @Video1, @Audio1."
    media_caps = ["audio-input", "image-references", "video-input"]
    entries = [
        (T2V, "Text to video", ["text-to-video"], "What happens in the video.",
         {"duration": duration, **ratio}, [], []),
        (I2V, "Image to video", ["first-last-frame", "image-to-video"], "What happens in the video.",
         {"duration": duration, "image_url": url("First frame of the video."),
          "end_image_url": url("Optional last frame.")}, ["image_url"], ["Output framing follows image_url."]),
        (R2V, "Reference to video", [*media_caps, "reference-to-video"], cite,
         {"duration": duration, **ratio, **refs,
          "video_urls": urls(1, 10, "Reference videos (up to 10, 2 to 30 s each, 30 s in total).")}, [],
         ["Provide image_urls, video_urls or audio_urls (audio alone is enough).", WITH_VIDEO]),
        (EDIT, "Video edit", [*media_caps, "edit", "video-edit"],
         "What to change in @Video1; images and audio can be cited too.",
         {"video_url": url("Video to edit (4 to 30 s); the result keeps its length and framing."), **refs},
         ["video_url"], ["The source video seconds are billed twice: as input and as output.", WITH_VIDEO]),
        (EXTEND, "Video extend", [*media_caps, "video-extend"], "What happens after the end of @Video1.",
         {"video_url": url("Video to continue (up to 30 s)."),
          "duration": {**duration, "description": "Length of the new video in seconds."}, **refs},
         ["video_url"], [WITH_VIDEO]),
    ]  # fmt: skip
    found = []
    for mid, workflow, capabilities, what, extra, required, notes in entries:
        entry = model(
            mid, name=NAME, workflow=workflow, family=FAMILY, output="video", capabilities=sorted(capabilities),
            properties={"prompt": prompt(20000, what), **common, **extra}, required=["prompt", *required],
            docs_url=DOCS, notes=[NOTE, BILLING, *notes],
            summary=f"{workflow} with Seedance 2.6, ByteDance's newest model, up to 4K and 30 s with sound.",
        )  # fmt: skip
        if mid == R2V:
            entry["input_schema"]["if"] = {"required": ["image_urls"]}
            entry["input_schema"]["else"] = {
                "if": {"required": ["video_urls"]},
                "else": {"required": ["audio_urls"]},
            }
        found.append(entry)
    return found


MODELS = _models()
BASE = ("prompt", "resolution", "generate_audio", "output_format")
REFS = ("image_urls", "audio_urls")
VIDEO_MODES = (R2V, EDIT, EXTEND)


def apimart() -> dict[str, Route]:
    p = "apimart"
    size = {"aspect_ratio": "size"}
    timed = (*BASE, "duration")
    specs = {
        T2V: Spec(p, APIMART, keep=timed, rename=size),
        I2V: Spec(p, APIMART, keep=(*timed, "image_url", "end_image_url"), fixed={"size": "adaptive"}, build=_frames),
        R2V: Spec(p, APIMART, keep=(*timed, *REFS, "video_urls"), rename=size,
                  fixed={"omni_reference_task_type": "reference"}),
        EDIT: Spec(p, APIMART, keep=(*BASE, "video_url", *REFS), build=_apimart_video,
                   fixed={"omni_reference_task_type": "edit", "duration": -1, "size": "adaptive"}),
        EXTEND: Spec(p, APIMART, keep=(*timed, "video_url", *REFS), build=_apimart_video,
                     fixed={"omni_reference_task_type": "extend", "size": "adaptive"}),
    }  # fmt: skip
    hold = ("APIMart first holds 30 s of output and refunds the difference after generating",)
    return {
        mid: Route(
            p, APIMART, spec, _seedance_price(APIMART), reserve=_seedance_reserve(APIMART), settles_later=True,
            notes=hold if mid == EDIT else (), check=_check(p, mid.rsplit("/", 1)[1], NAME) if mid in VIDEO_MODES else None,
        )
        for mid, spec in specs.items()
    }  # fmt: skip


def _fal_price(endpoint: str):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        unit = prices.get(endpoint)
        if unit is None or abs(unit - FAL_UNIT) >= 0.00005:
            return None
        resolution = i.get("resolution", "720p")
        seconds, rate = i.get("duration"), FAL_TOKENS[resolution][0]
        if i.get("video_url") or i.get("video_urls"):
            given = video_seconds(hints)
            if given is None:
                return None
            seconds, rate = given + (seconds or given), FAL_TOKENS[resolution][1]  # editar: sale lo que entra
        return round(PIXELS[resolution] * 24 / 1024 / 1000 * seconds * rate, 4) if seconds else None

    return price


def _fal_check(mode: str):
    limits = _check("fal", mode, NAME)

    def check(source: dict[str, Any], hints: dict[str, Any]) -> None:
        limits(source, hints)
        if (
            sum(len(source.get(k) or []) for k in (*REFS, "video_urls")) + bool(source.get("video_url"))
            > MAX_FAL_FILES
        ):
            raise unsupported("fal", f"{NAME} takes at most {MAX_FAL_FILES} reference files in total")

    return check


def fal() -> dict[str, Route]:
    p = "fal"
    text, image, reference = (f"{FAMILY}/{m}-to-video" for m in ("text", "image", "reference"))
    seconds = {"duration": str}
    specs = {
        T2V: Spec(p, text, keep=(*BASE, "aspect_ratio"), convert=seconds),
        I2V: Spec(p, image, keep=(*BASE, "image_url", "end_image_url"), convert=seconds, fixed={"aspect_ratio": "auto"}),
        R2V: Spec(p, reference, keep=(*BASE, "aspect_ratio", *REFS, "video_urls"), convert=seconds,
                  fixed={"task": "reference"}),
        EDIT: Spec(p, reference, keep=(*BASE, "video_url", *REFS), build=_apimart_video,
                   fixed={"task": "editing", "duration": "auto", "aspect_ratio": "auto"}),
        EXTEND: Spec(p, reference, keep=(*BASE, "video_url", *REFS), convert=seconds, build=_apimart_video,
                     fixed={"task": "extension", "aspect_ratio": "auto"}),
    }  # fmt: skip
    return {
        mid: Route(p, spec.model, spec, _fal_price(spec.model), settles_later=True,
                   check=_fal_check(mid.rsplit("/", 1)[1]) if mid in VIDEO_MODES else None)
        for mid, spec in specs.items()
    }  # fmt: skip
