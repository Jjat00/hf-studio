"""MAGI-2 (Sand AI) en APIMart y KIE: más rutas de los modelos `sand/magi-2/*` de Higgsfield.

Fuente (revisada el 2026-11-28): https://docs.apimart.ai/en/api-reference/videos/magi-2/generation.md. Modelo
`magi-2` en `POST /v1/videos/generations`: prompt hasta 15000, `duration` 4–30 s (5 por omisión), solo 1080p,
`aspect_ratio` 16:9|9:16|1:1|4:3|3:4|21:9 (21:9 no en imagen a video), `generate_audio` (encendido por omisión),
`seed` 0–2147483647. Imagen a video con `first_frame_image` y `last_frame_image`; referencias con `image_urls`
(hasta 10), `video_urls` y `audio_urls` (hasta 5 cada una) y `omni_reference_task_type: reference`. Sin edición
ni extensión. Precio por segundo pedido `magi-2|default`: 0,08 USD, igual que Higgsfield.

APIMart exige prompt en los tres modos (Higgsfield no en imagen ni en referencias): sin él la ruta es `unsupported`.
Sirve sobre todo de respaldo: Higgsfield hace una generación de MAGI-2 a la vez por cuenta, y si rechaza la
segunda por concurrencia el worker la pasa aquí cuando cabe en lo aprobado (mismo precio).

KIE (revisado el 2026-12-26): https://docs.kie.ai/market/magi-2/text-to-video.md (e `image-to-video`,
`reference-to-video`). `magi-2/{modo}` en `jobs/createTask`, con los mismos límites: prompt obligatorio de hasta 15000,
4 a 30 s, solo 1080p, `generate_audio` y `seed`. Imagen a video con `first_frame_url` y `last_frame_url`, sin
`aspect_ratio`; referencias en `reference_image_urls` (10), `reference_video_urls` y `reference_audio_urls` (5 cada una, 30 s
en total), que no se cobran. Tabla pública, `magi-2, text to video, 1080p`: 0,088 USD por segundo, un 10 % más cara.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, per_second, unsupported, video_seconds

NAME = "magi-2"
SEED_MAX = 2147483647
PROMPT_MAX = 15000
RATIOS = {"21:9", "16:9", "4:3", "1:1", "3:4", "9:16"}


def _id(mode: str) -> str:
    return f"sand/magi-2/{mode}"


def _price(i: dict[str, Any], h: dict[str, Any], p: dict[str, float]) -> float | None:
    return per_second(p, f"{NAME}|default", i.get("duration", 5))


def _build(mode: str, provider: str = "apimart", title: str = "APIMart"):
    def build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
        if not str(source.get("prompt") or "").strip():
            raise unsupported(provider, f"{title} needs a prompt for MAGI-2")
        if len(source["prompt"]) > PROMPT_MAX:  # Higgsfield admite 20000
            raise unsupported(
                provider, f"{title} takes prompts of up to {PROMPT_MAX:,} characters for MAGI-2"
            )
        seed = source.get("seed")
        if isinstance(seed, int) and seed > SEED_MAX:
            raise unsupported(provider, f"{title} takes seeds up to {SEED_MAX} for MAGI-2")
        if provider == "apimart" and mode == "reference-to-video":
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


KIE_KIND = {"text-to-video": "text to video", "image-to-video": "image to video",
            "reference-to-video": "reference to video"}  # fmt: skip
KIE_MAX_INPUT = 30  # segundos en total de videos de referencia


def _kie_price(mode: str):
    return lambda i, h, p: per_second(p, f"magi-2, {KIE_KIND[mode]}, 1080p", i.get("duration", 5))


def _kie_input(source: dict[str, Any], hints: dict[str, Any]) -> None:
    if (video_seconds(hints) or 0) > KIE_MAX_INPUT:
        raise unsupported("kie", f"KIE takes at most {KIE_MAX_INPUT} s of reference video for MAGI-2")


def kie() -> dict[str, Route]:
    base = ("prompt", "duration", "resolution", "generate_audio", "seed")
    media = {
        "text-to-video": {},
        "image-to-video": {"image_url": "first_frame_url", "end_image_url": "last_frame_url"},
        "reference-to-video": {f"{k}_urls": f"reference_{k}_urls" for k in ("image", "video", "audio")},
    }
    routes: dict[str, Route] = {}
    for mode, rename in media.items():
        name = f"magi-2/{mode}"
        ratio = {} if mode == "image-to-video" else {"aspect_ratio": RATIOS}
        spec = Spec(
            "kie", name, keep=base, rename=rename, allowed={"resolution": {"1080p"}, **ratio},
            drop=() if ratio else {"aspect_ratio"},  # la salida sigue al fotograma
            build=_build(mode, "kie", "KIE"),
        )  # fmt: skip
        routes[_id(mode)] = Route(
            "kie", name, spec, _kie_price(mode), check=_kie_input if mode == "reference-to-video" else None
        )
    return routes
