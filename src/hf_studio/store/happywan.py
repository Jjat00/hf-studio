"""HappyWan (Alibaba) en APIMart y KIE: segundas rutas de los modelos `alibaba/happy-wan*/` de Higgsfield.

HappyWan salió el 2026-12-08 (equipos de Wan y HappyHorse) en dos variantes con los mismos parámetros: estándar y
Prime (más rápida). Hace texto a video, primer y último fotograma, referencias (imágenes, videos y audios), edición
y extensión de un video, de 2 a 45 s, a 480p, 720p o 1080p. Prime hace además 4K en SDR o HDR (2026-12-18). Los ids lógicos son los de Higgsfield
(open.higgsfield.ai) y su catálogo es el que manda.

Fuentes (revisadas el 2026-12-18):

- APIMart: https://docs.apimart.ai/en/api-reference/videos/happywan/generation.md. Modelos `happywan` y
  `happywan-prime` en `POST /v1/videos/generations`. Fotogramas en `image_with_roles`; referencias en
  `image_urls` (con `generation_type: reference`), `video_urls` y `audio_urls`; edición y extensión con el video en
  `video_urls` y `omni_reference_task_type` `edit` o `extend`. Cobra por segundo la salida más los videos de
  entrada (`happywan|RES` para ambos; Prime tiene la fila `happywan-prime|RES-input` para la entrada). La edición
  retiene 45 s de salida más la entrada y devuelve la diferencia al terminar.
- KIE: https://docs.kie.ai/market/happywan/video.md y video-prime.md. Un endpoint (`happywan/video` y
  `happywan/video-prime`) para todo: `first_frame_url`/`last_frame_url`, `reference_*_urls` y
  `reference_task_type` (`reference`, `edit`, `extend`). Precio por segundo de salida más los segundos de los
  videos de entrada (`happywan, video generation, 480p`; Prime con filas `… output video` e `… input video`).

4K en Prime: `resolution: 4K`, `dynamic_range` sdr (por defecto) o hdr y los encuadres UHD y DCI, que los dos
proveedores solo admiten a 4K y nunca con primer o último fotograma. Filas de APIMart `happywan-prime|4K`, `|4K-HDR`,
`|4K-input` y `|4K-HDR-input`; de KIE, `happywan prime, video generation, 4k [hdr ]output|input video`.

Los dos proveedores aceptan clips de 2 a 45 s y 45 s en total como mucho (Higgsfield también limita a 45 s), y
prompts de hasta 20.000 caracteres (Higgsfield, 25.000): uno más largo deja fuera la ruta.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..providers.routes import Route, Spec, unsupported, video_seconds

FAMILIES = ("happy-wan", "happy-wan-prime")
MODES = ("text-to-video", "image-to-video", "reference-to-video", "video-edit", "video-extend")
MAX_INPUT_SECONDS = 45
MIN_CLIP_SECONDS = 2
# APIMart recorta el prompt a 20.000 caracteres y KIE no admite más; Higgsfield llega a 25.000.
MAX_PROMPT = 20000
APIMART_EDIT_RESERVE = 45  # segundos de salida que APIMart retiene al editar


def _id(family: str, mode: str) -> str:
    return f"alibaba/{family}/{mode}"


def _res(i: dict[str, Any]) -> str:
    return str(i.get("resolution", "1080p")).lower()


def _prompt(provider: str):
    """Un prompt más largo que el del proveedor deja la ruta fuera: nunca se recorta."""

    def check(value: Any) -> Any:
        if isinstance(value, str) and len(value) > MAX_PROMPT:
            raise unsupported(
                provider, f"HappyWan takes prompts of up to {MAX_PROMPT:,} characters on {provider}"
            )
        return value

    return check


def _hdr(i: dict[str, Any]) -> bool:
    return str(i.get("dynamic_range") or "").lower() == "hdr"


def _frame_ratio(provider: str):
    """Con primer o último fotograma las tiendas no admiten los encuadres UHD y DCI."""

    def check(value: Any) -> Any:
        if value in ("UHD", "DCI"):
            raise unsupported(provider, f"HappyWan takes no {value} framing with frames on {provider}")
        return _adaptive(value)

    return check


def _adaptive(value: Any) -> Any:
    return "adaptive" if value == "auto" else value


def _has_video(i: dict[str, Any]) -> bool:
    return bool(i.get("video_url") or i.get("video_urls"))


# (tabla de precios, resolución, HDR) -> (tarifa de salida, tarifa de entrada)
Rates = Callable[[dict[str, float], str, bool], tuple[float | None, float | None]]


def _pricer(mode: str, rates: Rates, output_seconds: float | None = None):
    """Salida × tarifa de salida + videos de entrada × tarifa de entrada. En la edición la salida dura lo que el
    video de origen; `output_seconds` fija la salida (lo que APIMart retiene al editar)."""

    def price(i: dict[str, Any], hints: dict[str, Any], prices: dict[str, float]) -> float | None:
        rate_out, rate_in = rates(prices, _res(i), _hdr(i))
        if rate_out is None or rate_in is None:
            return None
        seconds_in = 0.0
        if _has_video(i):
            measured = video_seconds(hints)
            if measured is None:
                return None
            seconds_in = measured
        if output_seconds is not None:
            seconds_out = output_seconds
        elif mode == "video-edit":
            seconds_out = seconds_in
        else:
            duration = i.get("duration")
            if not isinstance(duration, int | float) or duration <= 0:
                return None
            seconds_out = float(duration)
        return round(seconds_out * rate_out + seconds_in * rate_in, 4)

    return price


def _check(provider: str):
    """Solo se conoce la suma de los videos: con uno se comprueba el mínimo por clip; el total, siempre."""

    def check(source: dict[str, Any], hints: dict[str, Any]) -> None:
        count = len(source.get("video_urls") or []) + (1 if source.get("video_url") else 0)
        seconds = video_seconds(hints)
        if not count or seconds is None:
            return
        if seconds > MAX_INPUT_SECONDS + 0.2:
            raise unsupported(
                provider, f"HappyWan takes at most {MAX_INPUT_SECONDS} s of input video in total"
            )
        if seconds < MIN_CLIP_SECONDS * count - 0.2:
            raise unsupported(provider, f"HappyWan takes input videos of at least {MIN_CLIP_SECONDS} s each")

    return check


def _drop_empty(out: dict[str, Any], *keys: str) -> dict[str, Any]:
    for key in keys:
        if key in out and not out[key]:
            out.pop(key)  # una lista vacía no se envía
    return out


# --- APIMart ---------------------------------------------------------------------------------------------


def _apimart_model(family: str) -> str:
    return "happywan-prime" if family.endswith("prime") else "happywan"


def _apimart_rates(model: str) -> Rates:
    def rates(prices: dict[str, float], res: str, hdr: bool) -> tuple[float | None, float | None]:
        row = f"{model}|{res.upper()}{'-HDR' if hdr else ''}"
        out = prices.get(row)
        # La estándar cobra la entrada a la misma tarifa; Prime tiene su propia fila de entrada.
        return out, prices.get(f"{row}-input", out if model == "happywan" else None)

    return rates


def _apimart_frames(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    roles = []
    if first := out.pop("image_url", None):
        roles.append({"url": first, "role": "first_frame"})
    if last := out.pop("end_image_url", None):
        roles.append({"url": last, "role": "last_frame"})
    if not roles:
        raise unsupported("apimart", "HappyWan image to video needs a first or a last frame")
    out["image_with_roles"] = roles
    return out


def _apimart_task(task: str):
    def build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
        if video := out.pop("video_url", None):
            out["video_urls"] = [video]
        _drop_empty(out, "image_urls", "video_urls", "audio_urls")
        if task == "reference" and not (
            out.get("image_urls") or out.get("video_urls") or out.get("audio_urls")
        ):
            raise unsupported("apimart", "HappyWan reference to video needs at least one reference")
        if out.get("image_urls"):
            out["generation_type"] = "reference"  # sin esto, las imágenes solas serían fotogramas
        out["omni_reference_task_type"] = task
        return out

    return build


def apimart() -> dict[str, Route]:
    routes: dict[str, Route] = {}
    convert = {"resolution": str.upper, "aspect_ratio": _adaptive, "prompt": _prompt("apimart")}
    audio = {"generate_audio": "audio"}
    timed = ("prompt", "duration", "resolution", "dynamic_range", "aspect_ratio")
    for family in FAMILIES:
        model = _apimart_model(family)
        rates = _apimart_rates(model)
        specs = {
            "text-to-video": Spec("apimart", model, keep=timed, rename=audio, convert=convert),
            "image-to-video": Spec("apimart", model, keep=(*timed, "image_url", "end_image_url"), rename=audio,
                                   convert={**convert, "aspect_ratio": _frame_ratio("apimart")},
                                   build=_apimart_frames),
            "reference-to-video": Spec("apimart", model, keep=(*timed, "image_urls", "video_urls", "audio_urls"),
                                       rename=audio, convert=convert, build=_apimart_task("reference")),
            "video-edit": Spec("apimart", model, keep=("prompt", "resolution", "dynamic_range", "video_url", "image_urls", "audio_urls"),
                               rename=audio, convert=convert, build=_apimart_task("edit")),
            "video-extend": Spec("apimart", model, keep=("prompt", "duration", "resolution", "dynamic_range", "video_url"),
                                 rename=audio, convert=convert, build=_apimart_task("extend")),
        }  # fmt: skip
        for mode, spec in specs.items():
            extra: dict[str, Any] = {}
            if mode == "video-edit":
                extra = {
                    "reserve": _pricer(mode, rates, APIMART_EDIT_RESERVE),
                    "settles_later": True,
                    "notes": (
                        "APIMart first holds 45 s of output plus the input video and refunds the difference",
                        "The output lasts as long as the source video: approximate until it finishes",
                    ),
                }
            routes[_id(family, mode)] = Route(
                "apimart", model, spec, _pricer(mode, rates),
                check=_check("apimart") if mode in ("reference-to-video", "video-edit", "video-extend") else None,
                **extra,
            )  # fmt: skip
    return routes


# --- KIE ---------------------------------------------------------------------------------------------------


def _kie_model(family: str) -> str:
    return "happywan/video-prime" if family.endswith("prime") else "happywan/video"


def _kie_rates(family: str) -> Rates:
    def rates(prices: dict[str, float], res: str, hdr: bool) -> tuple[float | None, float | None]:
        if family.endswith("prime"):
            row = f"happywan prime, video generation, {res}{' hdr' if hdr else ''}"
            return prices.get(f"{row} output video"), prices.get(f"{row} input video")
        rate = prices.get(f"happywan, video generation, {res}")
        return rate, rate

    return rates


def _kie_refs(task: str):
    def build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
        _drop_empty(out, "reference_image_urls", "reference_video_urls", "reference_audio_urls")
        if task == "reference" and not any(
            out.get(k) for k in ("reference_image_urls", "reference_video_urls", "reference_audio_urls")
        ):
            raise unsupported("kie", "HappyWan reference to video needs at least one reference")
        out["reference_task_type"] = task
        if task in ("edit", "extend"):
            out["aspect_ratio"] = "adaptive"  # lo único que admiten
        if task == "edit":
            out["duration"] = -1  # la salida dura lo que el video de origen
        return out

    return build


def kie() -> dict[str, Route]:
    routes: dict[str, Route] = {}
    convert = {"resolution": str.upper, "aspect_ratio": _adaptive, "prompt": _prompt("kie")}
    refs = {"image_urls": "reference_image_urls", "video_urls": "reference_video_urls",
            "audio_urls": "reference_audio_urls", "generate_audio": "audio"}  # fmt: skip
    source = {"video_url": "reference_video_urls", "generate_audio": "audio"}
    as_list = {"video_url": lambda v: [v]}
    timed = ("prompt", "duration", "resolution", "dynamic_range", "aspect_ratio")
    for family in FAMILIES:
        model = _kie_model(family)
        rates = _kie_rates(family)
        specs = {
            "text-to-video": Spec("kie", model, keep=timed, rename={"generate_audio": "audio"}, convert=convert),
            "image-to-video": Spec("kie", model, keep=timed,
                                   convert={**convert, "aspect_ratio": _frame_ratio("kie")}, rename={
                "image_url": "first_frame_url", "end_image_url": "last_frame_url", "generate_audio": "audio"}),
            "reference-to-video": Spec("kie", model, keep=timed, rename=refs, convert=convert,
                                       build=_kie_refs("reference")),
            "video-edit": Spec("kie", model, keep=("prompt", "resolution", "dynamic_range"), convert={**convert, **as_list},
                               rename={**refs, **source}, build=_kie_refs("edit")),
            "video-extend": Spec("kie", model, keep=("prompt", "duration", "resolution", "dynamic_range"),
                                 convert={**convert, **as_list}, rename=source, build=_kie_refs("extend")),
        }  # fmt: skip
        for mode, spec in specs.items():
            routes[_id(family, mode)] = Route(
                "kie", model, spec, _pricer(mode, rates),
                check=_check("kie") if mode in ("reference-to-video", "video-edit", "video-extend") else None,
                settles_later=mode == "video-edit",
                notes=("The output lasts as long as the source video: approximate until it finishes",)
                if mode == "video-edit" else (),
            )  # fmt: skip
    return routes
