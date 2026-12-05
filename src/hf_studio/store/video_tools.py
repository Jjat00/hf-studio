"""Herramientas de video de las tiendas: los escaladores de video de Topaz y de KIE (KIE). Higgsfield no los vende.

Fuentes (revisadas el 2026-10-17):
- KIE, API unificada (`jobs/createTask`): https://docs.kie.ai/market/topaz/video-upscale.md
  (`topaz/video-upscale`: `video_url` MP4, MOV o MKV de hasta 50 MB, `upscale_factor` "1", "2" o "4").
- Tabla pública `api.kie.ai/client/v1/model-pricing/page`: por segundo de video,
  `topaz video upscaler, upscale factor 1x/2x` y `topaz video upscaler, upscale factor 4x`.
- KIE `video/upscale` («Kie - Video Upscale», revisado el 2026-11-11): https://docs.kie.ai/market/kie/video-upscale.md
  (`video_url` MP4, MOV o MKV de hasta 50 MB y 60 s; `resolution` 1080P|2K|4K es la caja de salida: el video se
  ajusta a ella sin recortar y conserva proporción, fotogramas, duración y audio). Precio por segundo
  (`creditUnit` «per second»): `kie video upscale, video to video, <1080p|2k|4k> output, per second`; como el
  video conserva sus fotogramas, se cotiza con la duración del de entrada.
- fal.ai, `fal-ai/topaz/upscale/video` (revisado el 2026-12-04, https://fal.ai/models/fal-ai/topaz/upscale/video/llms.txt):
  `video_url`, `upscale_factor` de 1 a 4. Por segundo según la salida: 0,01 USD hasta 720p, 0,02 hasta 1080p y 0,08
  por encima; el doble si la salida es de 60 fps (conserva los del original). El servidor mide el video al cotizar
  (`input_video_height`, `input_video_fps`); sin esas medidas se cotiza el peor caso (0,16 USD/s). Es la segunda
  ruta de Topaz: el router elige la más barata y, si KIE falla sin cobrar, pasa a fal.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, per_second, unsupported, video_seconds
from ._common import choice, model, upper, url

K = "kie"
F = "fal"
FAL_TOPAZ = "fal-ai/topaz/upscale/video"
KIE_UPSCALE = "kie/video-upscale"
KIE_UPSCALE_MAX_SECONDS = 60

MODELS = [
    model(
        "topaz/video-upscale", name="Topaz Video Upscale", workflow="Upscale video", family="topaz-video",
        output="video", capabilities=["video-edit", "video-input"],
        properties={
            "video_url": url("Video to upscale (MP4, MOV or MKV, up to 50 MB)."),
            "upscale_factor": choice([1, 2, 4], 2, "1 enhances at the same size; 2 or 4 multiply the resolution."),
        },
        required=["video_url"], docs_url="https://docs.kie.ai/market/topaz/video-upscale",
        summary="Upscale and enhance a video with Topaz through KIE or fal.ai (not offered by Higgsfield).",
        notes=["No prompt: Topaz enhances and upscales the video as it is. Runs on KIE and fal.ai.",
               "Billed per second of the input video; 4x costs more than 1x or 2x."],
    ),
    model(
        KIE_UPSCALE, name="KIE Video Upscale", workflow="Upscale video", family="kie-video-upscale",
        output="video", capabilities=["video-edit", "video-input"],
        properties={
            "video_url": url("Video to upscale (MP4, MOV or MKV, up to 50 MB and 60 s)."),
            "resolution": choice(["1080p", "2k", "4k"], "2k",
                                 "Output box (1920×1080, 2560×1440 or 3840×2160, rotated for portrait)."),
        },
        required=["video_url"], docs_url="https://docs.kie.ai/market/kie/video-upscale",
        summary="Upscale a video to 1080p, 2K or 4K with KIE's own upscaler (not offered by Higgsfield).",
        notes=[("No prompt: the video is fitted into the output box without cropping and keeps its aspect ratio, "
                "frame rate, length and audio. Runs on KIE only."),
               "Billed per second of the input video; higher outputs cost more."],
    ),
]  # fmt: skip


def _no_prompt(value: Any) -> Any:
    if value:
        raise unsupported(K, "Topaz video upscale takes no prompt")
    return None


def kie() -> dict[str, Route]:
    def price(i: dict, h: dict, p: dict) -> float | None:
        factor = "4x" if i.get("upscale_factor", 2) == 4 else "1x/2x"
        return per_second(p, f"topaz video upscaler, upscale factor {factor}", video_seconds(h))

    def kie_price(i: dict, h: dict, p: dict) -> float | None:
        row = f"kie video upscale, video to video, {i.get('resolution', '2k')} output, per second"
        return per_second(p, row, video_seconds(h))

    def max_length(source: dict, hints: dict) -> None:
        seconds = video_seconds(hints)
        if seconds is not None and seconds > KIE_UPSCALE_MAX_SECONDS:
            raise unsupported(K, f"KIE Video Upscale takes videos up to {KIE_UPSCALE_MAX_SECONDS} s")

    return {
        "topaz/video-upscale": Route(
            K, "topaz/video-upscale",
            Spec(K, "topaz/video-upscale", keep=("video_url",), convert={"upscale_factor": str, "prompt": _no_prompt}),
            price,
            notes=("Billed by the length of the input video",),
        ),
        KIE_UPSCALE: Route(
            K, "video/upscale",
            Spec(K, "video/upscale", keep=("video_url",), convert={"resolution": upper, "prompt": _no_prompt}),
            kie_price,
            notes=("Billed by the length of the input video",),
            check=max_length,
        ),
    }  # fmt: skip


def fal_topaz_price(i: dict, h: dict, p: dict) -> float | None:
    """Tarifa por segundo de salida de fal: la altura (lado corto) y los fps salen del video medido."""
    seconds = video_seconds(h)
    unit = p.get(FAL_TOPAZ)
    if seconds is None or unit is None or not any(abs(unit - k) < 0.0005 for k in (0.01, 0.02, 0.08)):
        return None
    width, height, fps = h.get("input_video_width"), h.get("input_video_height"), h.get("input_video_fps")
    if width and height:
        short = min(width, height) * float(i.get("upscale_factor", 2))
        rate = 0.01 if short <= 720 else 0.02 if short <= 1080 else 0.08
    else:
        rate = 0.08
    if fps is None or fps > 31:
        rate *= 2  # salida de 60 fps (o fps desconocidos: el peor caso)
    return round(rate * seconds, 4)


def fal() -> dict[str, Route]:
    return {
        "topaz/video-upscale": Route(
            F, FAL_TOPAZ,
            Spec(F, FAL_TOPAZ, keep=("video_url",), convert={"upscale_factor": float, "prompt": _no_prompt}),
            fal_topaz_price,
            notes=("Billed per second by output size; 60 fps doubles it",),
        ),
    }  # fmt: skip
