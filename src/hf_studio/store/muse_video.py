"""Muse Video en APIMart (`muse-video-ext`). Higgsfield y KIE no lo venden.

Fuentes (revisadas el 2026-11-11):
- APIMart `muse-video-ext`, `POST /v1/videos/generations`:
  https://docs.apimart.ai/en/api-reference/videos/muse-video-ext/generation.md. Un MP4 por tarea (`n` = 1), de
  2 a 10 s (`duration`, 10 por defecto), solo 720p y siempre con sonido (`audio: false` se rechaza). Texto a video
  o hasta 9 imágenes de referencia (11 MiB en total) que guían el video sin ser su primer fotograma exacto: por
  eso el modo con imágenes es «reference-to-video», no «image-to-video». `aspect_ratio` con 7 relaciones; sin ella,
  texto a video da 16:9 y con referencias sigue su composición (no se manda `"auto"`). No acepta `seed`,
  `negative_prompt`, fotogramas inicial y final, video ni audio de referencia.
- Precio (revisado el 2026-12-15): la tabla pública de APIMart (`/api/pricing/models/all`) cobra por segundo de
  salida con una sola fila, `muse-video-ext|720P` (0,012 USD/s; hasta el 2026-12 era 0,002352). Hasta el 2026-11-11 traía además
  `muse-video-ext|default` a 0,024 USD/s y el precio quedaba desconocido; esa fila ya no está.
- APIMart no dice quién hace el modelo; el id lógico usa `muse/` como Muse Image (`store/muse.py`).
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, per_second
from ._common import choice, model, prompt, urls
from .muse import check_reference_size

DOCS = "https://docs.apimart.ai/en/api-reference/videos/muse-video-ext/generation"
APIMART_MODEL = "muse-video-ext"
RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"]
MODES = {
    "text-to-video": ("Text to video", ["text-to-video"]),
    "reference-to-video": ("Reference to video", ["reference-to-video", "image-references"]),
}
RATE_KEY = f"{APIMART_MODEL}|720P"


def _id(mode: str) -> str:
    return f"muse/muse-video/{mode}"


def _models() -> list[dict[str, Any]]:
    found = []
    for mode, (workflow, capabilities) in MODES.items():
        refs = mode == "reference-to-video"
        properties: dict[str, Any] = {
            "prompt": prompt(description="What happens in the video; with images, how to use them."),
            "duration": choice(list(range(2, 11)), 5, "Length in seconds."),
            "aspect_ratio": choice(["auto", *RATIOS], "auto", "Output aspect ratio; auto follows the images.")
            if refs
            else choice(RATIOS, "16:9", "Output aspect ratio."),
        }
        required = ["prompt"]
        if refs:
            properties["image_urls"] = urls(
                1,
                9,
                "One to nine reference images (11 MB in total); they guide the video, not its first frame.",
            )
            required.append("image_urls")
        found.append(
            model(
                _id(mode), name="Muse Video", workflow=workflow, family="muse-video", output="video",
                capabilities=capabilities, properties=properties, required=required, docs_url=DOCS,
                notes=["Runs on APIMart only. One 720p video with sound per request, billed per second."],
            )
        )  # fmt: skip
    return found


MODELS = _models()


def _ratio(value: str) -> str | None:
    """`auto` no se envía: APIMart pide omitir la relación para que siga a las referencias."""
    return None if value == "auto" else value


def _price(i: dict, h: dict, p: dict) -> float | None:
    return per_second(p, RATE_KEY, i.get("duration"))  # siempre 720p


def apimart() -> dict[str, Route]:
    provider = "apimart"
    routes = {}
    for mode in MODES:
        spec = Spec(
            provider, APIMART_MODEL,
            keep=("prompt", "duration", "image_urls"),
            convert={"aspect_ratio": _ratio},
            fixed={"resolution": "720p", "n": 1},
        )  # fmt: skip
        routes[_id(mode)] = Route(provider, APIMART_MODEL, spec, _price, check=check_reference_size)
    return routes
