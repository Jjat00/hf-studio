"""Seedance 2.6 y Seedance 2.6 Flash (ByteDance, 2026-12), de 4 a 30 s, con sonido y referencias.

Seedance 2.6 hace 720p, 1080p y 4K con hasta 50 referencias; Flash es la versión rápida y barata (480p, 720p y 1080p,
hasta 20 referencias). KIE retiró Seedance. Fuentes (revisadas el 2026-12-26):

- Higgsfield, los mismos ids y campos (`bytedance/seedance-2.6/{text-to-video,…}` y `bytedance/seedance-2.6/flash/…`; Flash
  sin 480p). `/estimate` da USD por segundo de salida, sin sumar el video de entrada: 0,2647 / 0,6518 / 1,1052 a 720p /
  1080p / 4K, y con video de entrada 0,3264 / 0,7858 / 1,2309; Flash 0,12 / 0,24 en todos los modos.
- APIMart `seedance-2-6`: https://docs.apimart.ai/en/api-reference/videos/seedance-2-6/generation.md. Los mismos campos
  que Seedance 2.5 Flash (`image_with_roles` para primer y último fotograma, `omni_reference_task_type` reference,
  edit o extend, `size`), más `output_format`. Hasta 30 imágenes, 10 videos y 10 audios (30 s en total de video y de
  audio). Tabla pública por segundo: `seedance-2-6|720P` 0,25272, `|1080P` 0,62208, `|4K` 1,01088 USD y con video de
  entrada 0,1512 / 0,37424 / 0,62208 por segundo de salida más entrada. Liquida por tokens: precio aproximado. Editar
  (`duration: -1`) retiene 30 s de salida. Sin borradores.
- APIMart `seedance-2-6-flash`: https://docs.apimart.ai/en/api-reference/videos/seedance-2-6-flash/generation.md. Igual,
  con 480p en vez de 4K y hasta 10 imágenes, 5 videos y 5 audios: 0,039936 / 0,081216 / 0,163264 USD por segundo a
  480p / 720p / 1080p y 0,024576 / 0,048384 / 0,097216 con video de entrada.
- fal.ai `bytedance/seedance-2.6/{text,image,reference}-to-video` (https://fal.ai/models/bytedance/seedance-2.6/text-to-video)
  y `.../flash/...`: `task` reference, editing o extension; `duration` es texto. Cobra por mil tokens (alto × ancho ×
  segundos de salida y entrada × 24 / 1024): 0,0234 / 0,0256 / 0,0104 USD a 720p / 1080p / 4K y 0,0140 / 0,0154 / 0,0064
  con video de entrada; Flash 0,0094 / 0,0084 a 720p / 1080p y 0,0056 / 0,0050. La API de precios solo da la primera
  cifra; si cambia, la cotización queda desconocida. Aproximado: se cuentan los píxeles de 16:9, y las demás
  relaciones tienen casi los mismos.
No se exponen `web_search`, `return_last_frame`, `bitrate_mode`, `codec` ni la semilla (fal solo la admite con
referencias).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..providers.apimart_routes import _frames, _seedance_price, _seedance_reserve
from ..providers.routes import Route, Spec, unsupported, video_seconds
from ._common import choice, model, prompt, url, urls
from .seedance_flash import RATIOS, _apimart_video, _check

FAMILY = "bytedance/seedance-2.6"
FLASH = f"{FAMILY}/flash"
MODES = ("text-to-video", "image-to-video", "reference-to-video", "video-edit", "video-extend")
BILLING = "Billed by tokens on APIMart and fal.ai, so their quotes are approximate."
WITH_VIDEO = "With input video, APIMart and fal.ai also bill the input seconds, at a lower rate; Higgsfield bills only the output."
# Píxeles de un fotograma 16:9.
PIXELS = {"720p": 1280 * 720, "1080p": 1920 * 1080, "4k": 3840 * 2160}


@dataclass(frozen=True)
class Tier:
    """Una versión de Seedance 2.6: sus límites y sus tarifas en fal."""

    family: str
    name: str
    apimart: str
    resolutions: tuple[str, ...]
    files: tuple[int, int, int]  # imágenes, videos y audios de referencia
    fal_tokens: dict[str, tuple[float, float]]  # USD por mil tokens, sin y con video de entrada
    note: str
    summary: str

    def id(self, mode: str) -> str:
        return f"{self.family}/{mode}"

    @property
    def fal_unit(self) -> float:
        """Lo que da la API de precios de fal para los tres endpoints: la tarifa a 720p sin video."""
        return self.fal_tokens["720p"][0]


FULL = Tier(
    FAMILY, "Seedance 2.6", "seedance-2-6", ("720p", "1080p", "4k"), (30, 10, 10),
    {"720p": (0.0234, 0.0140), "1080p": (0.0256, 0.0154), "4k": (0.0104, 0.0064)},
    "ByteDance's newest Seedance: 720p, 1080p or 4K, 4 to 30 s with sound, through Higgsfield, APIMart or fal.ai.",
    "Seedance 2.6, ByteDance's newest model, up to 4K and 30 s with sound",
)  # fmt: skip
FAST = Tier(
    FLASH, "Seedance 2.6 Flash", "seedance-2-6-flash", ("480p", "720p", "1080p"), (10, 5, 5),
    {"720p": (0.0094, 0.0056), "1080p": (0.0084, 0.0050)},
    "The fast, cheap Seedance 2.6: up to 1080p, 4 to 30 s with sound, through APIMart (cheapest, and the only one with "
    "480p), Higgsfield or fal.ai. Use Seedance 2.6 for the best quality or 4K.",
    "Seedance 2.6 Flash, ByteDance's fast and cheap model, up to 1080p and 30 s with sound",
)  # fmt: skip
TIERS = (FULL, FAST)
T2V, I2V, R2V, EDIT, EXTEND = (FULL.id(m) for m in MODES)
MAX_FILES = 50


def _tier_models(tier: Tier) -> list[dict[str, Any]]:
    images, videos, audios = tier.files
    duration = {
        "type": "integer",
        "minimum": 4,
        "maximum": 30,
        "default": 5,
        "description": "Length in seconds.",
    }
    common = {
        "resolution": choice(list(tier.resolutions), "720p", "Output resolution."),
        "generate_audio": {
            "type": "boolean",
            "default": True,
            "description": "Generate a soundtrack (same price).",
        },
        "output_format": choice(["mp4", "mov"], "mp4", "mov keeps more color for editing."),
    }
    ratio = {"aspect_ratio": choice(RATIOS, "16:9", "Output aspect ratio.")}
    refs = {
        "image_urls": urls(
            1, images, f"Reference images (up to {images}): characters, products, places or styles."
        ),
        "audio_urls": urls(1, audios, f"Reference audio (up to {audios}, 2 to 30 s each, 30 s in total)."),
    }
    cite = "What happens in the video; cite references as @Image1, @Video1, @Audio1."
    media_caps = ["audio-input", "image-references", "video-input"]
    entries = [
        ("text-to-video", "Text to video", ["text-to-video"], "What happens in the video.",
         {"duration": duration, **ratio}, [], []),
        ("image-to-video", "Image to video", ["first-last-frame", "image-to-video"], "What happens in the video.",
         {"duration": duration, "image_url": url("First frame of the video."),
          "end_image_url": url("Optional last frame.")}, ["image_url"], ["Output framing follows image_url."]),
        ("reference-to-video", "Reference to video", [*media_caps, "reference-to-video"], cite,
         {"duration": duration, **ratio, **refs,
          "video_urls": urls(1, videos, f"Reference videos (up to {videos}, 2 to 30 s each, 30 s in total).")}, [],
         ["Provide image_urls, video_urls or audio_urls (audio alone is enough).", WITH_VIDEO]),
        ("video-edit", "Video edit", [*media_caps, "edit", "video-edit"],
         "What to change in @Video1; images and audio can be cited too.",
         {"video_url": url("Video to edit (4 to 30 s); the result keeps its length and framing."), **refs},
         ["video_url"], ["The result lasts as long as the source video.", WITH_VIDEO]),
        ("video-extend", "Video extend", [*media_caps, "video-extend"], "What happens after the end of @Video1.",
         {"video_url": url("Video to continue (up to 30 s)."),
          "duration": {**duration, "description": "Length of the new video in seconds."}, **refs},
         ["video_url"], [WITH_VIDEO]),
    ]  # fmt: skip
    found = []
    for mode, workflow, capabilities, what, extra, required, notes in entries:
        entry = model(
            tier.id(mode), name=tier.name, workflow=workflow, family=tier.family, output="video",
            capabilities=sorted(capabilities), properties={"prompt": prompt(20000, what), **common, **extra},
            required=["prompt", *required],
            docs_url=f"https://docs.apimart.ai/en/api-reference/videos/{tier.apimart}/generation",
            notes=[tier.note, BILLING, *notes], summary=f"{workflow} with {tier.summary}.",
        )  # fmt: skip
        if mode == "reference-to-video":
            entry["input_schema"]["if"] = {"required": ["image_urls"]}
            entry["input_schema"]["else"] = {
                "if": {"required": ["video_urls"]},
                "else": {"required": ["audio_urls"]},
            }
        found.append(entry)
    return found


MODELS = [entry for tier in TIERS for entry in _tier_models(tier)]
BASE = ("prompt", "resolution", "generate_audio", "output_format")
REFS = ("image_urls", "audio_urls")
VIDEO_MODES = ("reference-to-video", "video-edit", "video-extend")


def _limits(provider: str, tier: Tier, mode: str):
    """Los videos de entrada (30 s en total) y el total de archivos; None en los modos sin referencias."""
    if mode not in VIDEO_MODES:
        return None
    seconds = _check(provider, mode, tier.name)

    def check(source: dict[str, Any], hints: dict[str, Any]) -> None:
        seconds(source, hints)
        files = sum(len(source.get(k) or []) for k in (*REFS, "video_urls")) + bool(source.get("video_url"))
        if provider == "fal" and files > MAX_FILES:
            raise unsupported(provider, f"{tier.name} takes at most {MAX_FILES} reference files in total")

    return check


# --- Higgsfield ----------------------------------------------------------------------------------


def higgsfield() -> dict[str, Route]:
    p = "higgsfield"
    fields = (
        *BASE,
        "duration",
        "aspect_ratio",
        "image_url",
        "end_image_url",
        "video_url",
        *REFS,
        "video_urls",
    )
    return {
        tier.id(mode): Route(
            p, tier.id(mode),
            Spec(p, tier.id(mode), keep=fields, allowed={"resolution": [r for r in tier.resolutions if r != "480p"]}),
            check=_limits(p, tier, mode),
        )
        for tier in TIERS
        for mode in MODES
    }  # fmt: skip


# --- APIMart -------------------------------------------------------------------------------------


def apimart() -> dict[str, Route]:
    p = "apimart"
    size = {"aspect_ratio": "size"}
    timed = (*BASE, "duration")
    hold = ("APIMart first holds 30 s of output and refunds the difference after generating",)
    routes = {}
    for tier in TIERS:
        name = tier.apimart
        specs = {
            "text-to-video": Spec(p, name, keep=timed, rename=size),
            "image-to-video": Spec(p, name, keep=(*timed, "image_url", "end_image_url"), fixed={"size": "adaptive"},
                                   build=_frames),
            "reference-to-video": Spec(p, name, keep=(*timed, *REFS, "video_urls"), rename=size,
                                       fixed={"omni_reference_task_type": "reference"}),
            "video-edit": Spec(p, name, keep=(*BASE, "video_url", *REFS), build=_apimart_video,
                               fixed={"omni_reference_task_type": "edit", "duration": -1, "size": "adaptive"}),
            "video-extend": Spec(p, name, keep=(*timed, "video_url", *REFS), build=_apimart_video,
                                 fixed={"omni_reference_task_type": "extend", "size": "adaptive"}),
        }  # fmt: skip
        for mode, spec in specs.items():
            routes[tier.id(mode)] = Route(
                p, name, spec, _seedance_price(name), reserve=_seedance_reserve(name), settles_later=True,
                notes=hold if mode == "video-edit" else (), check=_limits(p, tier, mode),
            )  # fmt: skip
    return routes


# --- fal.ai --------------------------------------------------------------------------------------


def _fal_price(endpoint: str, tier: Tier):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        unit = prices.get(endpoint)
        resolution = i.get("resolution", "720p")
        if unit is None or abs(unit - tier.fal_unit) >= 0.00005 or resolution not in tier.fal_tokens:
            return None
        seconds, rate = i.get("duration"), tier.fal_tokens[resolution][0]
        if i.get("video_url") or i.get("video_urls"):
            given = video_seconds(hints)
            if given is None:
                return None
            seconds, rate = (
                given + (seconds or given),
                tier.fal_tokens[resolution][1],
            )  # editar: sale lo que entra
        return round(PIXELS[resolution] * 24 / 1024 / 1000 * seconds * rate, 4) if seconds else None

    return price


def fal() -> dict[str, Route]:
    p = "fal"
    routes = {}
    for tier in TIERS:
        text, image, reference = (f"{tier.family}/{m}-to-video" for m in ("text", "image", "reference"))
        common = {"convert": {"duration": str}, "allowed": {"resolution": tuple(tier.fal_tokens)}}
        specs = {
            "text-to-video": Spec(p, text, keep=(*BASE, "aspect_ratio"), **common),
            "image-to-video": Spec(p, image, keep=(*BASE, "image_url", "end_image_url"), fixed={"aspect_ratio": "auto"},
                                   **common),
            "reference-to-video": Spec(p, reference, keep=(*BASE, "aspect_ratio", *REFS, "video_urls"),
                                       fixed={"task": "reference"}, **common),
            "video-edit": Spec(p, reference, keep=(*BASE, "video_url", *REFS), build=_apimart_video,
                               fixed={"task": "editing", "duration": "auto", "aspect_ratio": "auto"}, **common),
            "video-extend": Spec(p, reference, keep=(*BASE, "video_url", *REFS), build=_apimart_video,
                                 fixed={"task": "extension", "aspect_ratio": "auto"}, **common),
        }  # fmt: skip
        for mode, spec in specs.items():
            routes[tier.id(mode)] = Route(
                p, spec.model, spec, _fal_price(spec.model, tier), settles_later=True, check=_limits(p, tier, mode)
            )  # fmt: skip
    return routes
