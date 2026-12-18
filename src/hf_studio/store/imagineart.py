"""Modelos propios de ImagineArt: ImagineArt 2.0, 1.5 y 1.5 Pro, Z-Image Turbo, mejora de imagen,
Frame 1.0 (video hablado desde una foto y un audio) y mejora de video. Solo corren en ImagineArt.

Fuentes (revisadas el 2026-12-18): documentación en https://platform.imagine.art/docs y el catálogo
público `GET https://api.imagine.art/v1/models`, del que salen los campos, las relaciones y los
límites de cada modelo; precios de `GET /v1/cost` (créditos, 1 = 0,003 USD), que el proveedor
convierte a USD en su tabla. Frame 1.0 cobra por segundo de audio de entrada y la mejora de video
por segundo del video de entrada, así que sus rutas leen esas duraciones de las pistas.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, per_second, per_unit
from ._common import choice, model, prompt, url, urls

DOCS = "https://platform.imagine.art/docs"
NOTE = "Runs on ImagineArt only (IMAGINE_API_KEY). One output per request."
STYLES = [
    "grain", "silver", "golden", "arctic", "vivid", "monochrome", "midnight", "symmetry",
    "sunbaked", "dust", "polished", "dread", "bleached", "graphic", "neon", "honey", "shadow",
    "crystal", "kodak", "mist",
]  # fmt: skip

# (id lógico, id en ImagineArt, nombre, familia, relaciones) de texto a imagen.
TEXT_TO_IMAGE = [
    ("imagineart/imagineart-2.0/text-to-image", "imagineart-2.0", "ImagineArt 2.0", "imagineart-2.0",
     ["1:1", "9:16", "16:9", "4:3", "3:4", "2:3", "3:2", "21:9", "4:5", "5:4"]),
    ("imagineart/imagineart-1.5/text-to-image", "imagineart-1.5", "ImagineArt 1.5", "imagineart-1.5",
     ["1:1", "9:16", "16:9", "4:3", "3:4", "1:3", "3:1", "2:3", "3:2"]),
    ("imagineart/imagineart-1.5-pro/text-to-image", "imagineart-1.5-pro", "ImagineArt 1.5 Pro",
     "imagineart-1.5-pro", ["1:1", "9:16", "16:9", "4:3", "3:4", "1:3", "3:1", "2:3", "3:2"]),
    ("imagineart/z-image-turbo/text-to-image", "z-image-turbo", "Z-Image Turbo", "z-image-turbo",
     ["1:1", "16:9", "4:3", "3:4", "3:1", "1:3", "3:2", "2:3", "21:9", "9:16"]),
]  # fmt: skip


def _models() -> list[dict[str, Any]]:
    found = []
    for model_id, _remote, name, family, ratios in TEXT_TO_IMAGE:
        properties: dict[str, Any] = {
            "prompt": prompt(2000),
            "aspect_ratio": choice(ratios, "1:1", "Output aspect ratio."),
        }
        if family.startswith("imagineart-1.5"):
            properties["style"] = {
                "type": "string",
                "enum": STYLES,
                "description": "Optional built-in look; leave it out for the model's own rendering.",
            }
        found.append(
            model(
                model_id,
                name=name,
                workflow="Text to image",
                family=family,
                output="image",
                capabilities=["text-to-image"],
                properties=properties,
                required=["prompt"],
                docs_url=DOCS,
                notes=[NOTE],
                summary=f"Text to image with {name} through ImagineArt (not offered by Higgsfield).",
            )
        )
    found.append(
        model(
            "imagineart/imagineart-2.0/edit",
            name="ImagineArt 2.0",
            workflow="Edit images",
            family="imagineart-2.0",
            output="image",
            capabilities=["edit", "image-references"],
            properties={
                "prompt": prompt(2000, "What to change and what to keep."),
                "image_urls": urls(1, 3, "One to three images to edit or combine."),
                "aspect_ratio": choice(
                    ["auto", "1:1", "9:16", "16:9", "4:3", "3:4", "2:3", "3:2", "21:9", "4:5", "5:4"],
                    "auto",
                    "Output aspect ratio; auto follows the input images.",
                ),
            },
            required=["prompt", "image_urls"],
            docs_url=DOCS,
            notes=[NOTE],
            summary="Edit images with ImagineArt 2.0 through ImagineArt (not offered by Higgsfield).",
        )
    )
    found.append(
        model(
            "imagineart/image-enhance",
            name="ImagineArt Image Enhance",
            workflow="Upscale",
            family="imagineart-image-enhance",
            output="image",
            capabilities=["edit"],
            properties={
                "image_url": url("The image to enhance and upscale."),
                "scale": choice(["2", "4", "8", "16"], "2", "Upscale factor."),
            },
            required=["image_url"],
            docs_url=DOCS,
            notes=[NOTE],
            summary="Upscale an image with ImagineArt Image Enhance (not offered by Higgsfield).",
        )
    )
    found.append(
        model(
            "imagineart/frame-1.0/image-to-video",
            name="ImagineArt Frame 1.0",
            workflow="Talking video",
            family="imagineart-frame-1.0",
            output="video",
            capabilities=["image-to-video", "audio-input"],
            properties={
                "image_url": url("The face or scene to animate."),
                "audio_url": url("The voice track the video speaks (1 to 60 seconds)."),
                "resolution": choice(["720p"], "720p", "Output resolution (the only one Frame 1.0 accepts)."),
                "prompt": prompt(500, "Optional direction for the performance."),
            },
            required=["image_url", "audio_url"],
            docs_url=DOCS,
            notes=[NOTE],
            summary="Talking video from a photo and a voice track with ImagineArt Frame 1.0.",
        )
    )
    found.append(
        model(
            "imagineart/video-upscale",
            name="ImagineArt Video Upscale",
            workflow="Upscale video",
            family="imagineart-video-upscale",
            output="video",
            capabilities=["video-edit", "video-input"],
            properties={"video_url": url("The video to upscale (1 to 300 seconds).")},
            required=["video_url"],
            docs_url=DOCS,
            notes=[NOTE],
            summary="Upscale a video with ImagineArt Video Upscale (not offered by Higgsfield).",
        )
    )
    return found


MODELS = _models()


def imagineart() -> dict[str, Route]:
    provider = "imagineart"
    routes: dict[str, Route] = {}
    for model_id, remote, _name, family, _ratios in TEXT_TO_IMAGE:
        keep = ("prompt", "aspect_ratio", "style") if family.startswith("imagineart-1.5") else (
            "prompt", "aspect_ratio",
        )  # fmt: skip
        routes[model_id] = Route(
            provider, remote, Spec(provider, remote, keep=keep),
            lambda i, h, p, r=remote: per_unit(p, r),
        )  # fmt: skip
    routes["imagineart/imagineart-2.0/edit"] = Route(
        provider, "imagineart-2.0-edit",
        Spec(provider, "imagineart-2.0-edit", keep=("prompt", "image_urls", "aspect_ratio")),
        lambda i, h, p: per_unit(p, "imagineart-2.0-edit"),
    )  # fmt: skip
    routes["imagineart/image-enhance"] = Route(
        provider, "imagineart-image-enhance",
        Spec(provider, "imagineart-image-enhance", keep=("image_url", "scale")),
        lambda i, h, p: per_unit(p, f"imagineart-image-enhance|{i.get('scale', '2')}"),
    )  # fmt: skip
    routes["imagineart/frame-1.0/image-to-video"] = Route(
        provider, "imagineart-frame-1.0",
        Spec(provider, "imagineart-frame-1.0", keep=("image_url", "audio_url", "resolution", "prompt")),
        lambda i, h, p: per_second(
            p, f"imagineart-frame-1.0|{i.get('resolution', '720p')}", h.get("input_audio_seconds")
        ),
    )  # fmt: skip
    routes["imagineart/video-upscale"] = Route(
        provider, "imagineart-video-upscale",
        Spec(provider, "imagineart-video-upscale", keep=("video_url",)),
        lambda i, h, p: per_second(p, "imagineart-video-upscale", h.get("input_video_seconds")),
    )  # fmt: skip
    return routes
