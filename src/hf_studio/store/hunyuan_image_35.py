"""HY Image 3.5 (Hunyuan, Tencent, 2026-12) en APIMart: la versión final del 3.5 Preview (`hunyuan_image.py`).

Fuente (revisada el 2026-12-30): https://docs.apimart.ai/en/api-reference/images/hy-image-v3.5/generation.md.
`hy-image-v3.5` en `POST /v1/images/generations`: `size` con 6 relaciones o `auto`, `resolution` 1K/2K/4K, hasta 5
`image_urls`, `negative_prompt`, `seed` y `generation_mode`, que sin enviarlo deduce el modelo. Aquí se elige con
`background` (transparent_normal) y, al editar, con `edit_mode` (single_local_edit, single_non_local_edit o
transparent_local_edit, que recorta el sujeto).
Precio por imagen `hy-image-v3.5|<1K|2K|4K>`; las transparentes, `-TRANSPARENT`, cuestan 1,5 veces más.

Fuera a propósito: las series (`multi`, de 2 a 10 imágenes), porque el modelo decide cuántas entrega, y las medidas en
píxeles.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, per_unit, unsupported
from ._common import choice, model, prompt, upper, urls

P = "apimart"
NAME = "hy-image-v3.5"
DOCS = "https://docs.apimart.ai/en/api-reference/images/hy-image-v3.5/generation"
T2I, EDIT = "tencent/hy-image-3.5/text-to-image", "tencent/hy-image-3.5/edit"
RATIOS = ["1:1", "4:3", "3:4", "16:9", "9:16", "21:9"]
EDIT_MODES = {
    "auto": None,
    "local": "single_local_edit",
    "global": "single_non_local_edit",
    "extract": "transparent_local_edit",
}


def _models() -> list[dict[str, Any]]:
    common = {
        "resolution": choice(["1k", "2k", "4k"], "1k", "Output resolution tier."),
        "background": choice(["auto", "transparent"], "auto", "transparent makes a PNG with no background."),
        "negative_prompt": {"type": "string", "description": "What to keep out of the image."},
        "seed": {"type": "integer", "minimum": 0, "maximum": 2147483647, "description": "Fixed seed."},
    }
    notes = [
        "Runs on APIMart only. Per image: $0.024 at 1k, $0.032 at 2k and $0.043 at 4k; 1.5 times when transparent.",
        "Ask for transparency with the background field, not only in the prompt.",
    ]
    return [
        model(
            T2I, name="HY Image 3.5", workflow="Text to image", family="hy-image-3-5", output="image",
            capabilities=["text-to-image"], required=["prompt"], docs_url=DOCS, notes=notes,
            properties={"prompt": prompt(), "aspect_ratio": choice(RATIOS, "1:1", "Output aspect ratio."), **common},
            summary="Tencent's HY Image 3.5: up to 4K, with transparent backgrounds.",
        ),
        model(
            EDIT, name="HY Image 3.5", workflow="Edit images", family="hy-image-3-5", output="image",
            capabilities=["edit", "image-references"], required=["prompt", "image_urls"], docs_url=DOCS, notes=notes,
            properties={
                "prompt": prompt(description="What to change; cite the images as Image 1, Image 2…"),
                "image_urls": urls(1, 5, "One to five images to edit or combine."),
                "edit_mode": choice(list(EDIT_MODES), "auto",
                                    "local keeps the rest of the image, global changes style or light, extract cuts "
                                    "the subject out on a transparent background."),
                "aspect_ratio": choice(["auto", *RATIOS], "auto", "auto follows the first image."), **common,
            },
            summary="Edits up to 5 images with Tencent's HY Image 3.5, or cuts a subject out of a photo.",
        ),
    ]  # fmt: skip


MODELS = _models()


def _transparent(i: dict[str, Any]) -> bool:
    return i.get("background") == "transparent" or i.get("edit_mode") == "extract"


def _build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    out.pop("background", None)
    edit_mode = out.pop("edit_mode", "auto")
    mode = EDIT_MODES[edit_mode]
    if source.get("background") == "transparent" and edit_mode != "extract":
        if edit_mode != "auto":
            raise unsupported(P, f"edit_mode {edit_mode} keeps the background; use auto or extract")
        mode = "transparent_normal"
    return {**out, "generation_mode": mode} if mode else out


def _price(i: dict[str, Any], h: dict[str, Any], p: dict[str, float]) -> float | None:
    tier = upper(i.get("resolution", "1k"))
    return per_unit(p, f"{NAME}|{tier}{'-TRANSPARENT' if _transparent(i) else ''}")


def apimart() -> dict[str, Route]:
    spec = Spec(
        P, NAME, keep=("prompt", "negative_prompt", "seed", "image_urls", "background", "edit_mode"),
        rename={"aspect_ratio": "size"}, convert={"resolution": upper}, fixed={"n": 1}, build=_build,
    )  # fmt: skip
    return {mid: Route(P, NAME, spec, _price) for mid in (T2I, EDIT)}


APIMART_IMAGE_MODELS = frozenset({NAME})
