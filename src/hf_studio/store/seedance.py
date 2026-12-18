"""Seedance (ByteDance) en las tiendas: las variantes que Higgsfield no tiene (1.0, 2.0 Fast y Mini).

Seedance 2.0 y 2.5 ya están en el catálogo con rutas de tienda (`providers/*_routes.py`); aquí no se repiten.

Fuentes (revisadas el 2026-12-18):
- APIMart `seedance-1-0-pro-quality` / `seedance-1-0-pro-fast`:
  https://docs.apimart.ai/en/api-reference/videos/doubao/generation.md (2–12 s, 480p–1080p, primer fotograma
  en `image_with_roles`; último fotograma solo en quality). Precio por segundo `<modelo>|<RES>`.
- APIMart `seedance-2.0-fast` / `seedance-2.0-mini`:
  https://docs.apimart.ai/en/api-reference/videos/seedance-2-0/generation.md (como `seedance-2.0`, pero solo
  480p y 720p). Precio por segundo `<modelo>|<RES>` y, con video de referencia, `|<RES>-input` por segundo de
  entrada más salida (igual que `seedance-2.0` en `apimart_routes`).
- Seedance 1.5 Pro ya no se ofrece: KIE cerró su `bytedance/seedance-1.5-pro` el 2026-11-11 y APIMart quitó
  sus filas `seedance-1-5-pro|*` de la tabla de precios el 2026-11-12. Su página
  (https://docs.apimart.ai/en/api-reference/videos/seedance-1-5-pro/generation.md) sigue sin aviso de retiro,
  pero sin precio ninguna tienda lo vende.
- KIE retiró todos sus Seedance el 2026-12-18 (tarifas, documentación y páginas): con él se va Seedance 1.0 Lite, que
  solo vendía KIE.
No se usan `seedance-2.0-face` ni `seedance-2.0-fast-face` de APIMart: tienen precio pero ninguna página de
documentación dice qué cambian ni cómo se piden.
"""

from __future__ import annotations

from typing import Any

from ..providers.apimart_routes import _frames, _seedance_price
from ..providers.routes import Route, Spec, per_second
from ._common import choice, model, prompt, url, urls

DOCS = "https://docs.apimart.ai/en/api-reference/videos/doubao/generation"
V2_DOCS = "https://docs.apimart.ai/en/api-reference/videos/seedance-2-0/generation"
RATIOS = ["16:9", "4:3", "1:1", "3:4", "9:16", "21:9"]
NOT_HIGGSFIELD = "Higgsfield does not offer this Seedance variant: it runs on APIMart."


def _seconds(minimum: int, maximum: int, default: int = 5) -> dict[str, Any]:
    return {"type": "integer", "minimum": minimum, "maximum": maximum, "default": default,
            "description": "Length in seconds."}  # fmt: skip


def _bool(default: bool, description: str) -> dict[str, Any]:
    return {"type": "boolean", "default": default, "description": description}


SEED = {"type": "integer", "minimum": -1, "maximum": 2147483647, "description": "Seed; -1 is random."}
AUDIO = _bool(True, "Generate a soundtrack with the video.")
FIRST = url("First frame of the video.")


def _entry(
    model_id: str,
    name: str,
    family: str,
    mode: str,
    properties: dict,
    required: list,
    notes: list,
    docs_url: str = DOCS,
):
    workflow, capabilities = {
        "text-to-video": ("Text to video", ["text-to-video"]),
        "image-to-video": ("Image to video", ["image-to-video", *(["first-last-frame"] if "end_image_url" in properties else [])]),
        "reference-to-video": ("Reference to video", ["audio-input", "image-references", "reference-to-video", "video-input"]),
    }[mode]  # fmt: skip
    return model(
        model_id, name=name, workflow=workflow, family=family, output="video", capabilities=capabilities,
        properties=properties, required=required, docs_url=docs_url, notes=[NOT_HIGGSFIELD, *notes],
    )  # fmt: skip


# --- Seedance 1.0 (lite, pro, pro-fast) ------------------------------------------------------------

V1 = {"pro": "Seedance 1.0 Pro", "pro-fast": "Seedance 1.0 Pro Fast"}


def _v1_models() -> list[dict[str, Any]]:
    found = []
    for tier, name in V1.items():
        for mode in ("text-to-video", "image-to-video"):
            props: dict[str, Any] = {
                "prompt": prompt(10000),
                "duration": _seconds(2, 12),
                "resolution": choice(["480p", "720p", "1080p"], "720p", "Output resolution."),
                "seed": SEED,
            }
            required = ["prompt"]
            if mode == "text-to-video":
                props["aspect_ratio"] = choice(RATIOS, "16:9", "Output aspect ratio.")
            else:
                props["image_url"] = FIRST
                required.append("image_url")
                if tier == "pro":
                    props["end_image_url"] = url("Optional last frame.")
            found.append(
                _entry(f"bytedance/seedance-1.0-{tier}/{mode}", name, f"seedance-1.0-{tier}", mode, props,
                       required, [])
            )  # fmt: skip
    return found


def _v1_apimart() -> dict[str, Route]:
    routes = {}
    for tier, name in (("pro", "seedance-1-0-pro-quality"), ("pro-fast", "seedance-1-0-pro-fast")):

        def price(i: dict, h: dict, p: dict, n: str = name) -> float | None:
            return per_second(p, f"{n}|{str(i.get('resolution', '720p')).upper()}", i.get("duration"))

        base = ("prompt", "duration", "resolution", "seed")
        routes[f"bytedance/seedance-1.0-{tier}/text-to-video"] = Route(
            "apimart", name, Spec("apimart", name, keep=(*base, "aspect_ratio")), price
        )
        frames = ("image_url", "end_image_url") if tier == "pro" else ("image_url",)
        routes[f"bytedance/seedance-1.0-{tier}/image-to-video"] = Route(
            "apimart",
            name,
            Spec("apimart", name, keep=(*base, *frames), build=_frames),
            price,
        )
    return routes


# --- Seedance 2.0 Fast y Mini (mismo esquema que bytedance/seedance-2.0/*, solo 480p y 720p) ---------

V2 = {"fast": ("Seedance 2.0 Fast", "seedance-2.0-fast"), "mini": ("Seedance 2.0 Mini", "seedance-2.0-mini")}


def _v2_models() -> list[dict[str, Any]]:
    found = []
    for variant, (name, _) in V2.items():
        common = {
            "prompt": prompt(description="What happens in the video."),
            "duration": _seconds(4, 15),
            "resolution": choice(["480p", "720p"], "720p", "Output resolution (no 1080p on this variant)."),
            "generate_audio": AUDIO,
        }
        ratio = {"aspect_ratio": choice(RATIOS, "16:9", "Output aspect ratio.")}
        family, base = f"seedance-2.0-{variant}", f"bytedance/seedance-2.0-{variant}"
        found.append(_entry(f"{base}/text-to-video", name, family, "text-to-video", {**common, **ratio},
                            ["prompt"], ["Output framing follows aspect_ratio."], V2_DOCS))  # fmt: skip
        frames = {"image_url": FIRST, "end_image_url": url("Optional last frame.")}
        found.append(_entry(f"{base}/image-to-video", name, family, "image-to-video", {**common, **frames},
                            ["image_url"], ["Output framing follows image_url."], V2_DOCS))  # fmt: skip
        refs = {
            "image_urls": urls(1, 9, "Reference images (up to 9)."),
            "video_urls": urls(1, 3, "Reference videos (up to 3, 15 s in total)."),
            "audio_urls": urls(1, 3, "Reference audio (up to 3, 15 s in total); needs images or videos too."),
        }
        entry = _entry(f"{base}/reference-to-video", name, family, "reference-to-video", {**common, **ratio, **refs},
                       [], ["Provide image_urls or video_urls; audio alone is not enough."], V2_DOCS)  # fmt: skip
        entry["input_schema"]["if"] = {"required": ["image_urls"]}
        entry["input_schema"]["else"] = {"required": ["video_urls"]}
        found.append(entry)
    return found


def _v2_apimart() -> dict[str, Route]:
    routes = {}
    keep = ("prompt", "duration", "resolution", "generate_audio")
    for variant, (_, name) in V2.items():
        base, price = f"bytedance/seedance-2.0-{variant}", _seedance_price(name)
        routes[f"{base}/text-to-video"] = Route(
            "apimart", name, Spec("apimart", name, keep=keep, rename={"aspect_ratio": "size"}), price
        )
        routes[f"{base}/image-to-video"] = Route(
            "apimart", name,
            Spec("apimart", name, keep=(*keep, "image_url", "end_image_url"), fixed={"size": "adaptive"},
                 build=_frames),
            price,
        )  # fmt: skip
        routes[f"{base}/reference-to-video"] = Route(
            "apimart", name,
            Spec("apimart", name, keep=(*keep, "image_urls", "video_urls", "audio_urls"),
                 rename={"aspect_ratio": "size"}),
            price,
        )  # fmt: skip
    return routes


MODELS = [*_v1_models(), *_v2_models()]


def apimart() -> dict[str, Route]:
    return {**_v1_apimart(), **_v2_apimart()}
