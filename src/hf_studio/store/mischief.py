"""Mischief 2 (TBC) en fal.ai: el video con sonido más barato con primer y último fotograma, a 768p.

Fuente (revisada el 2026-12-26): https://fal.ai/models/tbc/mischief/mischief-2/image-to-video/llms.txt. Un solo endpoint,
`tbc/mischief/mischief-2/image-to-video`: `image_url` es opcional (sin ella, texto a video) y `end_image_url` la necesita;
`duration` 5, 10 o 15 (texto), 16:9 o 9:16, `audio`, `seed` y `prompt_processing` original o enhanced. Sin `prompt` usa uno
de ejemplo, así que aquí es obligatorio. Prompt de hasta 2000 caracteres.

Precio: 0,02 USD por segundo pedido. La API de precios da 0,005 por «unit», una unidad de facturación sin explicar: si esa
cifra cambia, la cotización queda desconocida.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, unsupported
from ._common import choice, model, prompt, url

P = "fal"
ENDPOINT = "tbc/mischief/mischief-2/image-to-video"
T2V, I2V = "tbc/mischief-2/text-to-video", "tbc/mischief-2/image-to-video"
USD_PER_SECOND = 0.02
KNOWN_UNITS = (0.005, 0.02)
NOTE = "TBC's Mischief 2 through fal.ai only: 768p with sound for $0.02 per second."


def _entry(model_id: str, workflow: str, capabilities: list[str], extra: dict[str, Any]) -> dict[str, Any]:
    return model(
        model_id, name="Mischief 2", workflow=workflow, family="mischief-2", output="video", capabilities=capabilities,
        properties={
            "prompt": prompt(2000, "What happens in the video and what it sounds like."),
            **extra,
            "duration": choice([5, 10, 15], 5, "Length in seconds."),
            "aspect_ratio": choice(["16:9", "9:16"], "16:9", "Landscape or portrait; the frames are cropped to fit."),
            "generate_audio": {"type": "boolean", "default": True, "description": "Keep the audio the model makes."},
            "enable_prompt_expansion": {"type": "boolean", "default": True,
                                        "description": "Rewrite the prompt into a full scene script."},
            "seed": {"type": "integer", "minimum": 0, "maximum": 2147483647, "description": "Empty for random."},
        },
        required=["prompt", *(["image_url"] if extra else [])], docs_url=f"https://fal.ai/models/{ENDPOINT}",
        summary=f"{workflow} with sound at 768p for $0.02 per second, with TBC's Mischief 2 through fal.ai.",
        notes=[NOTE],
    )  # fmt: skip


MODELS = [
    _entry(T2V, "Text to video", ["text-to-video"], {}),
    _entry(I2V, "Image to video", ["first-last-frame", "image-to-video"],
           {"image_url": url("First frame of the video."), "end_image_url": url("Optional last frame.")}),
]  # fmt: skip


def _price(i: dict, hints: dict, prices: dict) -> float | None:
    unit = prices.get(ENDPOINT)
    if unit is None or not any(abs(unit - known) < 0.0005 for known in KNOWN_UNITS):
        return None
    return round(USD_PER_SECOND * int(i.get("duration") or 5), 4)


def _build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    if not str(source.get("prompt") or "").strip():
        raise unsupported(P, "Mischief 2 needs a prompt")
    return out


def fal() -> dict[str, Route]:
    spec = Spec(
        P, ENDPOINT, keep=("prompt", "image_url", "end_image_url", "aspect_ratio", "seed"),
        rename={"generate_audio": "audio", "enable_prompt_expansion": "prompt_processing"},
        convert={"duration": str, "enable_prompt_expansion": lambda on: "enhanced" if on else "original"}, build=_build,
    )  # fmt: skip
    return {mid: Route(P, ENDPOINT, spec, _price) for mid in (T2V, I2V)}
