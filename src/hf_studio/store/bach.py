"""Bach 1.0 Pro (2026-12) en APIMart, en sus dos modelos: Film (cine) y Ads (publicidad).

Fuente (revisada el 2026-12-30): https://docs.apimart.ai/en/api-reference/videos/bach-1.0-pro/generation.md.
`Bach-1.0-Pro-Film` y `Bach-1.0-Pro-Ads` en `POST /v1/videos/generations`, con los mismos campos: prompt hasta 6500,
`resolution` 480p/1080p/4k, `generate_audio`, `seed` 1 a 100000 y `task` t2v, i2v o r2v (siempre se envía: sin él, una o
dos `image_urls` se tomarían como fotogramas).
- Texto y fotogramas: 5 a 16 s. Referencias: 4 a 30 s, hasta 9 imágenes (16 si la salida pasa de 16 s), 3 videos y 3
  audios (16 s en total de cada uno), 12 en total (18 si pasa de 16 s), y al menos una imagen o un video.
- Edición: `task_mode: edit` con un solo video de 5 a 16 s; hereda duración y formato, y no se envían.
- Precio por segundo `Bach-1.0-Pro-<Film|Ads>|<480P|1080P|4K>` (0,024 / 0,096 / 0,192 USD). Se cobra la salida más la suma
  de los videos de referencia, cada una redondeada hacia arriba: editar 5 s cobra 10.
"""

from __future__ import annotations

import math
from typing import Any

from ..providers.routes import Route, Spec, per_second, unsupported, video_seconds
from ._common import choice, model, prompt, upper, url, urls

P = "apimart"
DOCS = "https://docs.apimart.ai/en/api-reference/videos/bach-1.0-pro/generation"
VARIANTS = {
    "film": ("Bach-1.0-Pro-Film", "Bach 1.0 Pro Film", "cinematic scenes"),
    "ads": ("Bach-1.0-Pro-Ads", "Bach 1.0 Pro Ads", "product and brand ads"),
}
RATIOS = ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16"]
MODES = ("text-to-video", "image-to-video", "reference-to-video", "video-edit")
MAX_INPUT = 16  # segundos en total de videos de referencia
MIN_EDIT = 5


def _id(variant: str, mode: str) -> str:
    return f"bach/1.0-pro/{variant}/{mode}"


def _seconds(low: int, high: int) -> dict[str, Any]:
    return {"type": "integer", "minimum": low, "maximum": high, "default": 5,
            "description": f"Length in seconds ({low} to {high})."}  # fmt: skip


def _models() -> list[dict[str, Any]]:
    price = (
        "Runs on APIMart only. Per second: $0.024 at 480p, $0.096 at 1080p and $0.192 at 4K, sound included."
    )
    common = {
        "resolution": choice(["480p", "1080p", "4k"], "1080p", "Output resolution."),
        "generate_audio": {"type": "boolean", "default": True, "description": "Add a synced audio track."},
        "seed": {"type": "integer", "minimum": 1, "maximum": 100000, "description": "Fixed seed."},
    }
    images = urls(0, 16, "Reference images, cited as @Image1, @Image2…: up to 9, or 16 for videos over 16 s.")
    audios = urls(0, 3, "Up to 3 audio clips, cited as @Audio1…, 2 to 16 s each and 16 s in total.")
    fields: dict[str, tuple[str, list[str], dict[str, Any], list[str], list[str]]] = {
        "text-to-video": ("Text to video", ["text-to-video"], {
            "duration": _seconds(5, 16), "aspect_ratio": choice(RATIOS, "16:9", "Output aspect ratio."),
        }, [], []),
        "image-to-video": ("Image to video", ["image-to-video", "first-last-frame"], {
            "image_url": url("First frame; the video follows its aspect ratio."),
            "end_image_url": url("Optional last frame."), "duration": _seconds(5, 16),
        }, ["image_url"], []),
        "reference-to-video": (
            "Reference to video", ["reference-to-video", "image-references", "video-input", "audio-input"], {
                "image_urls": images,
                "video_urls": urls(0, 3, "Up to 3 videos, cited as @Video1…, 2 to 16 s each and 16 s in total."),
                "audio_urls": audios, "duration": _seconds(4, 30),
                "aspect_ratio": choice(["auto", *RATIOS], "16:9", "Output aspect ratio."),
            }, [],
            ["Give at least one image or video. Seconds of reference video are charged like output seconds."],
        ),
        "video-edit": ("Video edit", ["video-edit", "video-input", "image-references", "audio-input"], {
            "video_url": url("The video to edit, 5 to 16 s; cite it as @Video1."),
            "image_urls": {**images, "maxItems": 9, "description": "Up to 9 reference images, cited as @Image1…"},
            "audio_urls": audios,
        }, ["video_url"],
            ["Keeps the source's length and aspect ratio. Charges input and output: editing 5 s costs 10 s."]),
    }  # fmt: skip
    return [
        model(
            _id(variant, mode), name=name, workflow=workflow, family=f"bach-1-0-pro-{variant}", output="video",
            capabilities=caps, docs_url=DOCS, required=["prompt", *required],
            properties={"prompt": prompt(6500, "The video to make, or the changes to make."), **extra, **common},
            summary=f"{workflow} with {name}, made for {what}: up to 4K with synced sound.",
            notes=[price, *notes],
        )
        for variant, (_, name, what) in VARIANTS.items()
        for mode, (workflow, caps, extra, required, notes) in fields.items()
    ]  # fmt: skip


MODELS = _models()


def _references(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    images, videos, audios = (source.get(f"{k}_urls") or [] for k in ("image", "video", "audio"))
    if not images and not videos:
        raise unsupported(P, "Bach 1.0 Pro needs at least one reference image or video")
    long = source.get("duration", 5) > 16
    if len(images) > (16 if long else 9):
        raise unsupported(P, "Bach 1.0 Pro takes up to 9 reference images (16 for videos over 16 s)")
    if len(images) + len(videos) + len(audios) > (18 if long else 12):
        raise unsupported(P, "Bach 1.0 Pro takes up to 12 references in total (18 for videos over 16 s)")
    return {k: v for k, v in out.items() if v != []}


def _edit(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    out["video_urls"] = [out.pop("video_url")]
    return {k: v for k, v in out.items() if v != []}


def _price(name: str, edit: bool):
    def price(i: dict[str, Any], h: dict[str, Any], p: dict[str, float]) -> float | None:
        seconds: float = 0 if edit else i.get("duration", 5)
        if edit or i.get("video_urls"):
            given = video_seconds(h)
            if given is None:
                return None
            seconds += math.ceil(given) * (2 if edit else 1)
        return per_second(p, f"{name}|{upper(i.get('resolution', '1080p'))}", seconds)

    return price


def _check(edit: bool):
    def check(source: dict[str, Any], hints: dict[str, Any]) -> None:
        given = video_seconds(hints)
        if given is None:
            return
        if given > MAX_INPUT:
            raise unsupported(P, f"Bach 1.0 Pro takes at most {MAX_INPUT} s of input video in total")
        if edit and given < MIN_EDIT:
            raise unsupported(P, f"Bach 1.0 Pro edits videos of {MIN_EDIT} s or more")

    return check


def apimart() -> dict[str, Route]:
    base = ("prompt", "resolution", "generate_audio", "seed")
    media = ("image_urls", "video_urls", "audio_urls")
    routes: dict[str, Route] = {}
    for variant, (name, _, _) in VARIANTS.items():
        specs = {
            "text-to-video": Spec(P, name, keep=(*base, "duration", "aspect_ratio"), fixed={"task": "t2v"}),
            "image-to-video": Spec(P, name, keep=(*base, "duration", "image_url", "end_image_url"),
                                   fixed={"task": "i2v", "aspect_ratio": "auto"}),
            "reference-to-video": Spec(P, name, keep=(*base, "duration", "aspect_ratio", *media),
                                       fixed={"task": "r2v"}, build=_references),
            "video-edit": Spec(P, name, keep=(*base, "video_url", "image_urls", "audio_urls"),
                               fixed={"task": "r2v", "task_mode": "edit"}, build=_edit),
        }  # fmt: skip
        for mode, spec in specs.items():
            edit = mode == "video-edit"
            check = _check(edit) if edit or mode == "reference-to-video" else None
            routes[_id(variant, mode)] = Route(P, name, spec, _price(name, edit), check=check)
    return routes
