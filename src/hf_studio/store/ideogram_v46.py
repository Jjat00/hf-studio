"""Ideogram 4.6 (la versión más nueva de Ideogram, 2026-11) en fal.ai: texto a imagen y edición.

Higgsfield tiene Ideogram 4.0 (`ideogram/v4.0`) y KIE la V3 (`ideogram.py`); la 4.6 solo la vende fal.

Fuentes (revisadas el 2026-12-04):
- https://fal.ai/models/ideogram/v4.6/llms.txt: `prompt`, `image_size` (auto o un preset de fal; medidas propias
  no se exponen), `quality` very_low/low/medium/high, `background` transparent/opaque, `enable_prompt_expansion`,
  `num_images` 1 a 8, `seed`. Por imagen, hasta 2K (4.194.304 píxeles): 0,008 / 0,03 / 0,06 / 0,10 USD; más de
  2K: low 0,06, medium 0,12, high 0,20.
- https://fal.ai/models/ideogram/v4.6/edit/llms.txt: `image_url`, `reference_image_urls` (hasta 4), `mask_url`
  (negro se edita, blanco se conserva), `edit_precision` regular/high, `quality`, `background`, `num_images`,
  `seed`. Hasta 2K: 0,008 / 0,03 / 0,06 / 0,22; más de 2K: low 0,06, medium 0,20, high 0,60.

Precio: `auto` y los presets de texto a imagen quedan en 2K o menos. La edición conserva el tamaño de la imagen de
origen, que el cotizador no conoce: se cotiza con la tarifa de más de 2K (lo que fal cobra como máximo), salvo con
`edit_precision` high, que reduce la imagen a 2K o menos. very_low siempre es 2K o menos.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec
from ._common import choice, model, prompt, url, urls

P = "fal"
TEXT = "ideogram/v4.6"
EDIT = "ideogram/v4.6/edit"
NOTE = "Only fal.ai sells Ideogram 4.6 (Higgsfield has 4.0, KIE the V3)."
SIZES = ["auto", "square_hd", "square", "portrait_4_3", "portrait_16_9", "landscape_4_3", "landscape_16_9"]
QUALITIES = ["very_low", "low", "medium", "high"]
# Precio por imagen de cada página: (hasta 2K, más de 2K). very_low solo existe hasta 2K.
TEXT_PRICES = {"very_low": (0.008, 0.008), "low": (0.03, 0.06), "medium": (0.06, 0.12), "high": (0.10, 0.20)}
EDIT_PRICES = {"very_low": (0.008, 0.008), "low": (0.03, 0.06), "medium": (0.06, 0.20), "high": (0.22, 0.60)}
UNIT = 0.001  # unidad de facturación que da la API de precios de fal desde 2026-12
DOCUMENTED = {
    TEXT: {UNIT, *(p for pair in TEXT_PRICES.values() for p in pair)},
    EDIT: {UNIT, *(p for pair in EDIT_PRICES.values() for p in pair)},
}


def _common() -> dict[str, Any]:
    return {
        "quality": choice(QUALITIES, "medium", "very_low $0.008, low $0.03, medium $0.06, high: see notes."),
        "background": choice(
            ["", "transparent", "opaque"],
            "",
            "transparent gives a PNG with alpha (empty: the model decides).",
        ),
        "num_images": {"type": "integer", "minimum": 1, "maximum": 8, "default": 1, "description": "Images."},
        "seed": {"type": "integer", "description": "Fixed seed for repeatable results."},
    }


MODELS = [
    model(
        "ideogram/v4.6/text-to-image",
        name="Ideogram 4.6",
        workflow="Text to image",
        family="ideogram-v4.6",
        output="image",
        capabilities=["text-to-image"],
        properties={
            "prompt": prompt(None, "What to generate; Ideogram is strong with text, logos and posters."),
            "image_size": choice(SIZES, "auto", "Size preset; auto picks about 2K."),
            "enable_prompt_expansion": {
                "type": "boolean",
                "default": True,
                "description": "Let Ideogram expand the prompt.",
            },
            **_common(),
        },
        required=["prompt"],
        docs_url="https://fal.ai/models/ideogram/v4.6",
        summary="Ideogram's newest model, best at text in images, logos and posters, through fal.ai.",
        notes=[NOTE, "Per image up to 2K: $0.008 very low, $0.03 low, $0.06 medium, $0.10 high."],
    ),
    model(
        "ideogram/v4.6/edit",
        name="Ideogram 4.6",
        workflow="Edit",
        family="ideogram-v4.6",
        output="image",
        capabilities=["edit", "image-references"],
        properties={
            "prompt": prompt(None, "What to change."),
            "image_url": url("Image to edit."),
            "mask_url": url("Optional mask with the image's size: black is edited, white is kept."),
            "reference_image_urls": urls(0, 4, "Up to 4 reference images (3 with a mask)."),
            "edit_precision": choice(
                ["regular", "high"], "regular", "high keeps every untouched pixel (works at 2K or less)."
            ),
            **_common(),
        },
        required=["prompt", "image_url"],
        docs_url="https://fal.ai/models/ideogram/v4.6/edit",
        summary="Edits an image with Ideogram 4.6 (with an optional mask and references) through fal.ai.",
        notes=[
            NOTE,
            "Per image up to 2K: $0.008 / $0.03 / $0.06 / $0.22; above 2K: low $0.06, medium $0.20, high $0.60.",
            "The source size is unknown when quoting, so a regular edit is quoted at the above-2K price.",
        ],
    ),
]


def _priced(endpoint: str, per_image):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        unit = prices.get(endpoint)
        if unit is None or not any(abs(unit - known) < 0.0005 for known in DOCUMENTED[endpoint]):
            return None
        return round(per_image(i) * int(i.get("num_images", 1)), 4)

    return price


def _text(i: dict) -> float:
    return TEXT_PRICES[i.get("quality", "medium")][0]


def _edit(i: dict) -> float:
    small, large = EDIT_PRICES[i.get("quality", "medium")]
    return small if i.get("edit_precision") == "high" else large


def _unset(value: str) -> str | None:
    return value or None


def fal() -> dict[str, Route]:
    common = ("quality", "num_images", "seed")
    return {
        "ideogram/v4.6/text-to-image": Route(
            P, TEXT,
            Spec(P, TEXT, convert={"background": _unset},
                 keep=("prompt", "image_size", "enable_prompt_expansion", "background", *common)),
            _priced(TEXT, _text),
        ),
        "ideogram/v4.6/edit": Route(
            P, EDIT,
            Spec(P, EDIT, convert={"background": _unset},
                 keep=("prompt", "image_url", "mask_url", "reference_image_urls", "edit_precision", "background",
                       *common)),
            _priced(EDIT, _edit),
        ),
    }  # fmt: skip
