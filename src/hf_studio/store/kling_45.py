"""Kling 4.5 Preview (2026-12-14): borrador a 480p y su final a 1080p, en Higgsfield y fal.ai.

Los tres modelos (texto e imagen a video y el final que pasa un borrador a 1080p) son de Higgsfield y están escritos a
mano en `catalog.json`; este módulo añade la ruta de fal.ai y lo que el router y la API necesitan del borrador. APIMart y KIE no lo tienen todavía.

Fuentes (revisadas el 2026-12-14):
- Higgsfield: https://open.higgsfield.ai/models/kling-video/v4.5-preview/text-to-video/playground (y
  `image-to-video`, `finalize-draft`). `resolution: 480p` hace un borrador, igual que `draft: true`; el final es
  `kling-video/v4.5-preview/finalize-draft` con `draft_id` = el `request_id` del borrador. `/estimate`: «Rates in USD
  per video second: 480p draft: $0.049; 1080p: $0.197», y el final cobra $0.197 por segundo del borrador. La ficha
  no dice cuánto vale el borrador: se asumen 7 días, como el de Seedance 2.5 en Higgsfield.
- fal.ai: https://fal.ai/models/kling/v4.5-preview/text-to-video/llms.txt (e `image-to-video`, `draft-to-video`).
  Mismo precio. Su borrador devuelve un `draft_id` en la salida (no es el id de la petición) que HF Studio no
  guarda: por eso fal.ai solo hace aquí la versión a 1080p y los borradores van a Higgsfield.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from ..providers.routes import Route, Spec, unsupported

FAMILY = "kling-video/v4.5-preview"
NAME = "Kling 4.5 Preview"
TEXT = f"{FAMILY}/text-to-video"
IMAGE = f"{FAMILY}/image-to-video"
BASES = (TEXT, IMAGE)
FINAL_ID = f"{FAMILY}/finalize-draft"
HIGGSFIELD_FINAL = FINAL_ID  # el mismo id en Higgsfield, con `draft_id` en vez de `draft_generation_id`
EXPIRES = {"higgsfield": timedelta(days=7)}
FINAL_USD = 0.197  # por segundo del borrador (Higgsfield y fal.ai, 2026-12-14)
FAL_1080P_USD = 0.197
FAL_RATES = {0.049, 0.197}  # tarifas publicadas por segundo: la de fal debe ser una de ellas
FAL_TEXT = "kling/v4.5-preview/text-to-video"
FAL_IMAGE = "kling/v4.5-preview/image-to-video"


def is_draft(model_id: str, arguments: dict[str, Any] | None) -> bool:
    """Un borrador es Kling 4.5 Preview a 480p (o con `draft: true`, como lo acepta Higgsfield)."""
    args = arguments or {}
    return model_id in BASES and (args.get("resolution") == "480p" or args.get("draft") is True)


def _only_1080p(logical: dict[str, Any], hints: dict[str, Any]) -> None:
    if logical.get("resolution") != "1080p":
        raise unsupported("fal", "fal.ai drafts can't be finished here yet; 480p drafts run on Higgsfield")


def _price(endpoint: str):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        unit = prices.get(endpoint)
        if unit is None or not any(abs(unit - known) < 0.0005 for known in FAL_RATES):
            return None
        return round(FAL_1080P_USD * int(i.get("duration") or 10), 4)

    return price


def fal() -> dict[str, Route]:
    notes = ("fal.ai makes the 1080p version only; 480p drafts go to Higgsfield",)
    return {
        TEXT: Route(
            "fal", FAL_TEXT,
            Spec("fal", FAL_TEXT, keep=("prompt", "duration", "resolution", "aspect_ratio")),
            _price(FAL_TEXT), notes=notes, check=_only_1080p,
        ),
        IMAGE: Route(
            "fal", FAL_IMAGE,
            Spec("fal", FAL_IMAGE, rename={"image_url": "start_image_url"},
                 keep=("prompt", "end_image_url", "duration", "resolution")),
            _price(FAL_IMAGE), notes=notes, check=_only_1080p,
        ),
    }  # fmt: skip
