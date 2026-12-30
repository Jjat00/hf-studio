"""Qwen Image 3.5 (Alibaba, 2026-12-23) en fal.ai. Ni Higgsfield ni APIMart ni KIE lo venden todavía.

Fuentes (revisadas el 2026-12-30): https://fal.ai/models/alibaba/qwen-image-3.5/text-to-image/llms.txt y
https://fal.ai/models/alibaba/qwen-image-3.5/edit/llms.txt. Prompt hasta 5000, `image_size` `{width, height}` entre
512×512 y 2048×2048 píxeles en total, `background` transparent (png o webp), `num_images` 1 a 6, `seed`,
`enable_prompt_expansion` (encendido si no se envía) y `output_format`. Editar: 1 a 10 `image_urls` y `consistent_edit`,
que conserva lo que no se pide cambiar y no admite fondo transparente.
Precio publicado por imagen: 0,012 USD hasta 2.250.000 píxeles y 0,024 por encima; editar suma 0,008 por imagen de
entrada. La API de precios da la unidad de facturación, 0,004: 3, 6 y 2 unidades.
Al editar con `auto`, el tamaño lo elige el modelo: se cotiza la tarifa alta, lo máximo que puede cobrar.
"""

from __future__ import annotations

import math
from typing import Any

from ..providers.routes import Route, Spec, per_unit, unsupported
from ._common import choice, model, prompt, urls

P = "fal"
T2I, EDIT = "alibaba/qwen-image-3.5/text-to-image", "alibaba/qwen-image-3.5/edit"
RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9", "9:21"]
SIDE = {"1k": 1024, "2k": 2048}
UNIT = 0.004  # la unidad con la que cuadran los precios publicados
OUTPUT_UNITS = {"1k": 3, "2k": 6}
INPUT_UNITS = 2


def pixels(ratio: str, resolution: str) -> dict[str, int]:
    """Medida con el área del nivel (1024² o 2048²), en múltiplos de 16 hacia abajo para no pasarse del máximo."""
    w, h = (int(x) for x in ratio.split(":"))
    area = SIDE[resolution] ** 2
    return {
        "width": int(math.sqrt(area * w / h)) // 16 * 16,
        "height": int(math.sqrt(area * h / w)) // 16 * 16,
    }


def _models() -> list[dict[str, Any]]:
    common = {
        "resolution": choice(["1k", "2k"], "1k", "1k is about 1 megapixel and 2k about 4."),
        "num_images": {"type": "integer", "minimum": 1, "maximum": 6, "default": 1, "description": "Images."},
        "background": choice(["auto", "transparent"], "auto", "transparent needs png or webp."),
        "output_format": choice(["png", "jpeg", "webp"], "png", "Output file format."),
        "enable_prompt_expansion": {"type": "boolean", "default": True,
                                    "description": "Rewrite the prompt first."},
        "seed": {"type": "integer", "minimum": 0, "maximum": 2147483647, "description": "Fixed seed."},
    }  # fmt: skip
    note = "Runs on fal.ai only. Per image: $0.012 at 1k and $0.024 at 2k."
    return [
        model(
            T2I, name="Qwen Image 3.5", workflow="Text to image", family="qwen-image-3-5", output="image",
            capabilities=["text-to-image"], required=["prompt"], docs_url=f"https://fal.ai/models/{T2I}",
            properties={"prompt": prompt(5000), "aspect_ratio": choice(RATIOS, "1:1", "Output aspect ratio."),
                        **common},
            summary="Alibaba's Qwen Image 3.5: sharp text and layouts up to 4 megapixels, or transparent images.",
            notes=[note],
        ),
        model(
            EDIT, name="Qwen Image 3.5", workflow="Edit images", family="qwen-image-3-5", output="image",
            capabilities=["edit", "image-references"], required=["prompt", "image_urls"],
            docs_url=f"https://fal.ai/models/{EDIT}",
            properties={"prompt": prompt(5000, "What to change; cite the images in order as image 1, image 2…"),
                        "image_urls": urls(1, 10, "One to ten images, 384 to 2048 px per side."),
                        "aspect_ratio": choice(["auto", *RATIOS], "auto", "auto lets the model choose the size."),
                        "consistent_edit": {"type": "boolean", "default": False,
                                            "description": "Keep everything outside the requested change."},
                        **common},
            summary="Edits or combines up to 10 images with Alibaba's Qwen Image 3.5.",
            notes=[note, "Each input image adds $0.008.",
                   "With aspect ratio auto the model chooses the size, so the quote uses the 2k rate."],
        ),
    ]  # fmt: skip


MODELS = _models()


def _build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    transparent = source.get("background") == "transparent"
    if transparent and source.get("output_format") == "jpeg":
        raise unsupported(P, "A transparent background needs png or webp output")
    if transparent and source.get("consistent_edit"):
        raise unsupported(P, "consistent_edit cannot be combined with a transparent background")
    ratio, resolution = out.pop("aspect_ratio", "1:1"), out.pop("resolution", "1k")
    if ratio == "auto":
        if resolution == "2k":
            raise unsupported(P, "Choose an aspect ratio to get 2k; with auto the model picks the size")
        return out
    return {**out, "image_size": pixels(ratio, resolution)}


def _price(endpoint: str):
    def price(i: dict[str, Any], h: dict[str, Any], p: dict[str, float]) -> float | None:
        unit = p.get(endpoint)
        if unit is None or abs(unit - UNIT) > 1e-9:
            return None  # cambió la facturación: no se adivina
        tier = "2k" if i.get("aspect_ratio") == "auto" else i.get("resolution", "1k")
        units = OUTPUT_UNITS[tier] * int(i.get("num_images", 1)) + INPUT_UNITS * len(
            i.get("image_urls") or []
        )
        return per_unit(p, endpoint, units)

    return price


def fal() -> dict[str, Route]:
    keep = ("prompt", "aspect_ratio", "resolution", "num_images", "background", "output_format", "seed",
            "enable_prompt_expansion", "image_urls", "consistent_edit")  # fmt: skip
    return {e: Route(P, e, Spec(P, e, keep=keep, build=_build), _price(e)) for e in (T2I, EDIT)}
