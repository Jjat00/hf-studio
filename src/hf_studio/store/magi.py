"""MAGI-2 (Sand AI) en APIMart: segunda ruta de los modelos `sand/magi-2/*` de Higgsfield.

Fuente (revisada el 2026-11-28): https://docs.apimart.ai/en/api-reference/videos/magi-2/generation.md. Modelo
`magi-2` en `POST /v1/videos/generations`: prompt hasta 15000, `duration` 4–30 s (5 por omisión), solo 1080p,
`aspect_ratio` 16:9|9:16|1:1|4:3|3:4|21:9 (21:9 no en imagen a video), `generate_audio` (encendido por omisión),
`seed` 0–2147483647. Imagen a video con `first_frame_image` y `last_frame_image`; referencias con `image_urls`
(hasta 10), `video_urls` y `audio_urls` (hasta 5 cada una) y `omni_reference_task_type: reference`. Sin edición
ni extensión. Precio por segundo pedido `magi-2|default`: 0,08 USD, igual que Higgsfield.

APIMart exige prompt en los tres modos (Higgsfield no en imagen ni en referencias): sin él la ruta es `unsupported`.
Sirve sobre todo de respaldo: Higgsfield hace una generación de MAGI-2 a la vez por cuenta, y si rechaza la
segunda por concurrencia el worker la pasa aquí cuando cabe en lo aprobado (mismo precio).
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, per_second, unsupported

NAME = "magi-2"
SEED_MAX = 2147483647
PROMPT_MAX = 15000
RATIOS = {"21:9", "16:9", "4:3", "1:1", "3:4", "9:16"}


def _id(mode: str) -> str:
    return f"sand/magi-2/{mode}"


def _price(i: dict[str, Any], h: dict[str, Any], p: dict[str, float]) -> float | None:
    return per_second(p, f"{NAME}|default", i.get("duration", 5))


def _build(mode: str):
    def build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
        if not str(source.get("prompt") or "").strip():
            raise unsupported("apimart", "APIMart needs a prompt for MAGI-2")
        if len(source["prompt"]) > PROMPT_MAX:  # Higgsfield admite 20000
            raise unsupported(
                "apimart", f"APIMart takes prompts of up to {PROMPT_MAX:,} characters for MAGI-2"
            )
        seed = source.get("seed")
        if isinstance(seed, int) and seed > SEED_MAX:
            raise unsupported("apimart", f"APIMart takes seeds up to {SEED_MAX} for MAGI-2")
        if mode == "reference-to-video":
            out["omni_reference_task_type"] = "reference"
        return out

    return build


def apimart() -> dict[str, Route]:
    routes: dict[str, Route] = {}
    base = ("prompt", "duration", "resolution", "aspect_ratio", "generate_audio", "seed")
    for mode in ("text-to-video", "image-to-video", "reference-to-video"):
        keep: tuple[str, ...] = base
        rename: dict[str, str] = {}
        ratios = RATIOS
        if mode == "image-to-video":
            keep = (*base, "image_url", "end_image_url")
            rename = {"image_url": "first_frame_image", "end_image_url": "last_frame_image"}
            ratios = RATIOS - {"21:9"}
        elif mode == "reference-to-video":
            keep = (*base, "image_urls", "video_urls", "audio_urls")
        spec = Spec(
            "apimart", NAME, keep=keep, rename=rename,
            allowed={"resolution": {"1080p"}, "aspect_ratio": ratios}, build=_build(mode),
        )  # fmt: skip
        routes[_id(mode)] = Route("apimart", NAME, spec, _price)
    return routes
