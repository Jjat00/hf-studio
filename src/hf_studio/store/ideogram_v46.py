"""Ideogram 4.6 (la versión más nueva de Ideogram, 2026-11) en fal.ai y su versión Dev en KIE: texto a imagen y edición.

Higgsfield tiene Ideogram 4.0 (`ideogram/v4.0`) y KIE la V3 (`ideogram.py`) y la 4.6 Dev, que es otro modelo (sin
niveles de calidad ni máscara): por eso va con su propio id.

Fuentes (revisadas el 2026-12-04):
- https://fal.ai/models/ideogram/v4.6/llms.txt: `prompt`, `image_size` (auto o un preset de fal; medidas propias
  no se exponen), `quality` very_low/low/medium/high, `background` transparent/opaque, `enable_prompt_expansion`,
  `num_images` 1 a 8, `seed`. Por imagen, hasta 2K (4.194.304 píxeles): 0,008 / 0,03 / 0,06 / 0,10 USD; más de
  2K: low 0,06, medium 0,12, high 0,20.
- https://fal.ai/models/ideogram/v4.6/edit/llms.txt: `image_url`, `reference_image_urls` (hasta 4), `mask_url`
  (negro se edita, blanco se conserva), `edit_precision` regular/high, `quality`, `background`, `num_images`,
  `seed`. Hasta 2K: 0,008 / 0,03 / 0,06 / 0,22; más de 2K: low 0,06, medium 0,20, high 0,60.
- KIE, 4.6 Dev (revisado el 2026-12-18): https://docs.kie.ai/market/ideogram/v4-6-dev-text-to-image.md y
  `v4-6-dev-edit.md`. `image_size` preset o `{width, height}` (256 a 4096, múltiplos de 32, hasta 6:1),
  `enable_prompt_expansion` (solo texto), `seed`, `image_url` y hasta 4 `reference_image_urls`. 0,025 USD hasta
  2048×2048 píxeles y 0,05 por encima. La edición `auto` conserva el tamaño del original: el servidor lo mide
  (`store.MEASURE_IMAGE`) y, sin medida, se cotiza la tarifa alta.
- https://fal.ai/models/ideogram/v4.6/layerize/llms.txt (revisado el 2026-12-27): separa una `image_url` (JPEG, PNG o WebP
  hasta 50 MB) en un fondo y una capa por objeto; `prompt` opcional (hasta 2048), `resolution` auto/1K/2K. 0,04 USD más 0,03
  por capa, hasta 30 cobradas (0,94 como máximo). Cuántas capas salen se sabe al final: sin precio, como las demás
  descomposiciones. No se expone `editable_text`: devuelve textos y fuentes como datos, no como imágenes.

Precio en fal: `auto` y los presets de texto a imagen quedan en 2K o menos. La edición conserva el tamaño de la imagen de
origen, que el cotizador no conoce: se cotiza con la tarifa de más de 2K (lo que fal cobra como máximo), salvo con
`edit_precision` high, que reduce la imagen a 2K o menos. very_low siempre es 2K o menos.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, per_unit, unsupported
from ._common import choice, model, prompt, url, urls

P = "fal"
TEXT = "ideogram/v4.6"
EDIT = "ideogram/v4.6/edit"
LAYERS = "ideogram/v4.6/layerize"
LAYERS_ID = "ideogram/v4.6/layer-decomposition"
NOTE = "Only fal.ai sells the full Ideogram 4.6 (Higgsfield has 4.0; KIE the V3 and the cheaper 4.6 Dev)."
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
DEV_TEXT, DEV_EDIT = "ideogram/v4.6-dev/text-to-image", "ideogram/v4.6-dev/edit"
DEV_2K_PIXELS = 2048 * 2048  # hasta aquí, la tarifa de 2K de KIE; más, la de 4K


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


def _dev_models() -> list[dict[str, Any]]:
    side = {"type": "integer", "minimum": 256, "maximum": 4096, "multipleOf": 32}
    size = {
        "width": {**side, "description": "Custom width in pixels (with height; replaces image_size). Above 2048x2048 "
                                         "pixels in total it costs $0.05."},
        "height": {**side, "description": "Custom height in pixels (with width)."},
        "seed": {"type": "integer", "minimum": 0, "maximum": 2147483647, "description": "Fixed seed."},
    }  # fmt: skip
    common = {"name": "Ideogram 4.6 Dev", "family": "ideogram-v4.6-dev", "output": "image"}
    note = "Through KIE. $0.025 per image up to 2048x2048 pixels, $0.05 above."
    entries = [
        model(
            DEV_TEXT, workflow="Text to image", capabilities=["text-to-image"],
            properties={"prompt": prompt(5000, "What to generate; strong with text, logos and posters."),
                        "image_size": choice(SIZES, "auto", "Size preset; auto is 2048x2048."),
                        "enable_prompt_expansion": {"type": "boolean", "default": True,
                                                    "description": "Let Ideogram expand the prompt (slower)."},
                        **size},
            required=["prompt"], docs_url="https://docs.kie.ai/market/ideogram/v4-6-dev-text-to-image",
            summary="Ideogram 4.6 Dev: text, logos and posters up to 4K at a flat low price, through KIE.",
            notes=[note], **common,
        ),
        model(
            DEV_EDIT, workflow="Edit", capabilities=["edit", "image-references"],
            properties={"prompt": prompt(5000, "What to change."), "image_url": url("Image to edit."),
                        "reference_image_urls": urls(0, 4, "Up to 4 more images to combine."),
                        "image_size": choice(SIZES, "auto", "auto keeps the size of the image and its untouched parts."),
                        **size},
            required=["prompt", "image_url"], docs_url="https://docs.kie.ai/market/ideogram/v4-6-dev-edit",
            summary="Edits or combines images with Ideogram 4.6 Dev at a flat low price, through KIE.",
            notes=[note], **common,
        ),
    ]  # fmt: skip
    for entry in entries:
        entry["input_schema"]["dependentRequired"] = {"width": ["height"], "height": ["width"]}
    return entries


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
    model(
        LAYERS_ID,
        name="Ideogram 4.6",
        workflow="Layer decomposition",
        family="ideogram-v4.6",
        output="image",
        capabilities=["edit"],
        properties={
            "image_url": url("Flat image to split into layers (JPEG, PNG or WebP, up to 50 MB)."),
            "prompt": prompt(
                2048, "Optional: what to separate. Empty puts every distinct object on its own layer."
            ),
            "resolution": choice(["auto", "1k", "2k"], "auto", "Resolution tier of the layers."),
        },
        required=["image_url"],
        docs_url="https://fal.ai/models/ideogram/v4.6/layerize",
        summary="Splits a flat image into a background and transparent object layers with Ideogram 4.6, through fal.ai.",
        notes=[
            "Only fal.ai sells it. Returns the background first, then one image per object, in drawing order.",
            (
                "Unknown price: $0.04 per image plus $0.03 per layer, and the number of layers is only known at the "
                "end. fal.ai charges at most 30 layers, so never more than $0.94."
            ),
        ],
    ),
    *_dev_models(),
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


def _tier(value: str) -> str:
    return value if value == "auto" else value.upper()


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
        LAYERS_ID: Route(
            P, LAYERS,
            Spec(P, LAYERS, keep=("image_url", "prompt"), convert={"resolution": _tier}),
            lambda i, h, p: None,
            notes=("fal.ai bills $0.04 plus $0.03 per layer, and the model decides how many there are; at most $0.94",),
        ),
    }  # fmt: skip


def _dev_size(source: dict, out: dict) -> dict:
    """KIE recibe la medida propia como `image_size: {width, height}`."""
    width, height = out.pop("width", None), out.pop("height", None)
    if width is None and height is None:
        return out
    if not width or not height or max(width, height) > 6 * min(width, height):
        raise unsupported("kie", "Ideogram 4.6 Dev needs width and height together, up to 6:1")
    return {**out, "image_size": {"width": width, "height": height}}


def _dev_price(row: str, edit: bool):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        if i.get("width") and i.get("height"):
            large = i["width"] * i["height"] > DEV_2K_PIXELS
        elif edit and i.get("image_size", "auto") == "auto":
            large = (hints.get("input_image_pixels") or DEV_2K_PIXELS + 1) > DEV_2K_PIXELS
        else:
            large = False
        tier = "4k (>2048×2048)" if large else "2k (≤2048×2048)"
        return per_unit(prices, f"ideogram 4.6 dev, {row}, {tier}")

    return price


def kie() -> dict[str, Route]:
    text, edit = "ideogram/v4-6-dev-text-to-image", "ideogram/v4-6-dev-edit"
    size = ("image_size", "width", "height", "seed")
    return {
        DEV_TEXT: Route(
            "kie", text, Spec("kie", text, keep=("prompt", "enable_prompt_expansion", *size), build=_dev_size),
            _dev_price("text to image", False),
        ),
        DEV_EDIT: Route(
            "kie", edit,
            Spec("kie", edit, keep=("prompt", "image_url", "reference_image_urls", *size), build=_dev_size),
            _dev_price("image edit", True),
        ),
    }  # fmt: skip
