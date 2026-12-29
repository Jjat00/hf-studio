"""Muse Image 2 y Muse Video 2 de Meta (2026-12-16) en APIMart, KIE, fal.ai y Higgsfield.

Fuentes (revisadas el 2026-12-17):
- APIMart, imagen: https://docs.apimart.ai/en/api-reference/images/muse-image-ext/generation.md («Muse Image 2.0
  Ext»). `muse-image-2-ext` en `/v1/images/generations`; el id `muse-image-ext` que usaba HF Studio queda como
  heredado «con los mismos parámetros» y la tabla de precios los junta en una fila (`id` muse-image-ext, `name`
  muse-image-2-ext): Muse Image en APIMart ya es Muse Image 2. Una imagen WebP por tarea (`n` = 1), hasta 10
  referencias (11 MiB en total), `aspect_ratio` con 8 relaciones (sin ella o con `auto` sigue a las referencias),
  `resolution` 1K (por defecto) o 2K. Tabla pública: `muse-image-ext|1K` 0,0048 USD y `|2K` 0,0072 por imagen.
- APIMart, video: https://docs.apimart.ai/en/api-reference/videos/muse-video-ext/generation.md («Muse Video 2.0
  Ext»). `muse-video-2-ext` en `/v1/videos/generations`; `muse-video-ext` también queda como heredado. 4 a 30 s
  (`duration`, 10 por defecto: se envía siempre), solo 720p y siempre con sonido. Sin imágenes, texto a video;
  `generation_type: frame` con una imagen que es el primer fotograma; `reference` con 1 a 10 referencias. Tabla
  pública: `muse-video-ext|720P` 0,012 USD por segundo de salida.
- fal.ai: https://fal.ai/models/meta/muse-image-2/llms.txt (y `/edit`) y
  https://fal.ai/models/meta/muse-video-2/text-to-video/llms.txt (e `image-to-video`, `reference-to-video`,
  `video-to-video`, `continue-video`). Imagen: 0,01 USD por imagen, hasta 10 por petición, `aspect_ratio` libre.
  Video: 4 a 30 s a 720p; las referencias se citan @Image1, @Video1, @Audio1 en el prompt (hasta 20 imágenes, 5
  videos y 5 audios); video a video y continuar también los vende KIE. Precio publicado en cada ficha: 0,08 USD por
  segundo generado, más 0,08 por segundo de video de entrada en video a video (se suman todos) y al continuar
  (solo cuentan sus últimos 30 s). `GET /models/pricing` dice 0,04 por segundo: se cotiza con 0,08, lo publicado,
  para no quedar por debajo de lo que cobre.
- KIE (revisado el 2026-12-18): https://docs.kie.ai/market/muse/video-2-0.md. `muse/video-2-0`: `reference_images` (hasta
  20), `reference_videos` (hasta 5, 30 s en total), `reference_audios` (hasta 5), `previous_video`, `ratio`,
  `resolution` 720p, `duration` 4 a 30. Tabla pública: 0,03 USD por segundo generado, sin recargo por el video de
  entrada. No tiene primer fotograma exacto (solo «usa @Image1 como primer fotograma» en el prompt): la imagen a video
  no va por KIE. Su `auto` elige la relación por el prompt, no por el video de entrada, así que esos modos exigen una
  relación explícita.
- KIE, imagen (revisado el 2026-12-26): https://docs.kie.ai/market/muse/image-2-0.md. `muse/image-2-0`: `images` (hasta
  10), `aspect_ratio` (con `auto`), `resolution` 1K o 2K, `output_format`; una imagen por petición y ningún otro campo.
  Tabla pública: 0,005 USD a 1K o 2K, así que a 2K es la más barata.
- Higgsfield (revisado el 2026-12-26), con otros ids: https://open.higgsfield.ai/models/meta/muse-video-2.0/edit/api-reference.
  `meta/muse-image-2.0/{text-to-image,edit}` (`resolution` en minúscula, una imagen) y
  `meta/muse-video-2.0/{text-to-video,reference-to-video,edit,extend}` (4 a 30 s, 720p). `/estimate` da el precio exacto:
  0,08 USD por segundo de salida (0,04 hasta el 2027-01-01), sin cobrar el video de entrada, y 0,01 por imagen. Video a
  video va a `reference-to-video`, que cita @Video1 y admite varios; `edit` solo recibe uno. No acepta `auto`: con esa
  relación solo continúa videos, donde la salida siempre sigue al original. No hay imagen a video.

Los ids de antes (`muse/muse-image/…`, `muse/muse-video/…`) son alias de estos en `catalog.ALIASES`.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, only_default, per_second, per_unit, unsupported, video_seconds
from ._common import choice, model, prompt, url, urls

IMAGE_DOCS = "https://fal.ai/models/meta/muse-image-2"
VIDEO_DOCS = "https://fal.ai/models/meta/muse-video-2/text-to-video"
APIMART_IMAGE, APIMART_VIDEO = "muse-image-2-ext", "muse-video-2-ext"
# Filas de la tabla de APIMart: siguen bajo el id heredado.
APIMART_IMAGE_RATE, APIMART_VIDEO_RATE = "muse-image-ext", "muse-video-ext|720P"
IMAGE_RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9"]
VIDEO_RATIOS = ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"]  # las de fal; APIMart acepta todas
FAL_VIDEO_USD = 0.08  # por segundo, generado o de entrada (ver arriba)
MAX_CONTINUE_INPUT = 30  # fal solo envía los últimos 30 s del video a continuar
MAX_REFERENCE_BYTES = 11 * 1024 * 1024  # APIMart rechaza las referencias que sumen más (sin cobro)

T2I, EDIT = "meta/muse-image-2/text-to-image", "meta/muse-image-2/edit"


def _video(mode: str) -> str:
    return f"meta/muse-video-2/{mode}"


T2V, I2V, R2V, V2V, CONTINUE = (
    _video(m)
    for m in ("text-to-video", "image-to-video", "reference-to-video", "video-to-video", "continue-video")
)


def _duration() -> dict[str, Any]:
    return choice(list(range(4, 31)), 5, "Length in seconds (4 to 30).")


def _auto_ratio(what: str) -> dict[str, Any]:
    return choice(["auto", *VIDEO_RATIOS], "auto", f"Output aspect ratio; auto follows {what}.")


def _refs(max_items: int, note: str = "") -> dict[str, Any]:
    return urls(
        0, max_items, f"Reference images (characters, products, places); cite them as @Image1, @Image2…{note}"
    )


AUDIO_REFS = urls(0, 5, "Up to 5 voice or music clips, cited as @Audio1, @Audio2… (KIE and fal.ai).")


def _image_models() -> list[dict[str, Any]]:
    common = {
        "resolution": choice(["1K", "2K"], "1K", "1K (about 1 MP) or 2K."),
        "num_images": {"type": "integer", "minimum": 1, "maximum": 4, "default": 1,
                       "description": "Images (more than 1 runs on fal.ai)."},
    }  # fmt: skip
    note = "Meta's Muse Image 2 through APIMart (cheapest at 1K), KIE (cheapest at 2K), Higgsfield or fal.ai."
    return [
        model(
            T2I, name="Muse Image 2", workflow="Text to image", family="muse-image-2", output="image",
            capabilities=["text-to-image"],
            properties={"prompt": prompt(description="What to generate."),
                        "aspect_ratio": choice(IMAGE_RATIOS, "1:1", "Output aspect ratio."), **common},
            required=["prompt"], docs_url=IMAGE_DOCS,
            summary="Meta's Muse Image 2: portraits, products, posters and places with fine detail.", notes=[note],
        ),
        model(
            EDIT, name="Muse Image 2", workflow="Edit images", family="muse-image-2", output="image",
            capabilities=["edit", "image-references"],
            properties={"prompt": prompt(description="What to change and what to keep."),
                        "image_urls": urls(1, 10, "One to ten reference images (11 MB in total on APIMart)."),
                        "aspect_ratio": choice(["auto", *IMAGE_RATIOS], "auto",
                                               "Output aspect ratio; auto follows the reference images."),
                        **common},
            required=["prompt", "image_urls"], docs_url=f"{IMAGE_DOCS}/edit",
            summary="Edits or combines up to 10 images with Meta's Muse Image 2.", notes=[note],
        ),
    ]  # fmt: skip


def _video_models() -> list[dict[str, Any]]:
    sound = "One 720p video with sound, 4 to 30 s."
    both = f"{sound} APIMart (cheapest), KIE, Higgsfield or fal.ai."
    frame = f"{sound} APIMart (cheapest) or fal.ai."
    video_input = (
        f"{sound} Choose an aspect ratio to use KIE, much cheaper ($0.03 per generated second). With auto, continuing a "
        "video runs on Higgsfield (output seconds only) and editing one on fal.ai ($0.08 per second, input included)."
    )
    entries = [
        (T2V, "Text to video", ["text-to-video"],
         {"aspect_ratio": choice(VIDEO_RATIOS, "16:9", "Output aspect ratio.")}, [], both),
        (I2V, "Image to video", ["image-to-video"],
         {"image_url": url("First frame of the video."), "aspect_ratio": _auto_ratio("the image")},
         ["image_url"], frame),
        (R2V, "Reference to video", ["reference-to-video", "image-references"],
         {"image_urls": urls(1, 10, "One to ten reference images (characters, products, places), cited as @Image1, "
                                    "@Image2… in the prompt; 11 MB in total on APIMart."),
          "audio_urls": AUDIO_REFS, "aspect_ratio": choice(VIDEO_RATIOS, "16:9", "Output aspect ratio.")},
         ["image_urls"], both),
        (V2V, "Video to video", ["video-edit", "video-input", "image-references"],
         {"video_urls": urls(1, 5, "One to five videos of 4 s or more, cited as @Video1, @Video2…"),
          "image_urls": _refs(20), "audio_urls": AUDIO_REFS, "aspect_ratio": _auto_ratio("the first video")},
         ["video_urls"], video_input),
        (CONTINUE, "Continue video", ["video-extend", "video-input"],
         {"video_url": url("The clip to continue (4 s or more; only its last 30 s count)."),
          "image_urls": _refs(20), "audio_urls": AUDIO_REFS, "aspect_ratio": _auto_ratio("the video")},
         ["video_url"], video_input),
    ]  # fmt: skip
    found = []
    for model_id, workflow, capabilities, extra, required, note in entries:
        properties = {
            "prompt": prompt(description="What happens; cite references as @Image1, @Video1, @Audio1."),
            "duration": _duration(),
            **extra,
        }
        found.append(
            model(
                model_id, name="Muse Video 2", workflow=workflow, family="muse-video-2", output="video",
                capabilities=capabilities, properties=properties, required=["prompt", *required],
                docs_url=VIDEO_DOCS.replace("text-to-video", model_id.rsplit("/", 1)[1]),
                summary=f"{workflow} with Meta's Muse Video 2: realistic clips up to 30 s with synced sound.",
                notes=[note],
            )
        )  # fmt: skip
    return found


MODELS = [*_image_models(), *_video_models()]


def _omit_auto(value: str) -> str | None:
    """`auto` no se envía: los dos proveedores siguen entonces a las imágenes o al video de entrada."""
    return None if value == "auto" else value


def check_reference_size(_: dict[str, Any], hints: dict[str, Any]) -> None:
    """Referencias subidas a HF Studio que pesan más de 11 MB en total: se avisa al cotizar, no al enviar."""
    total = hints.get("input_image_bytes") or 0
    if total > MAX_REFERENCE_BYTES:
        raise unsupported(
            "apimart",
            f"Muse takes at most 11 MB of reference images in total; these weigh {total / 1048576:.1f} MB. "
            "Use smaller images (e.g. 1280 px JPEG).",
        )


def _one_image(title: str):
    """Los que hacen una imagen por petición, sin campo para pedir más."""

    def convert(count: int) -> None:
        if count != 1:
            raise unsupported(title.lower(), f"{title} makes one Muse image per request")

    return convert


# --- Higgsfield ----------------------------------------------------------------------------------

H = "higgsfield"
HIGGSFIELD_MAX_INPUT_VIDEO = 30


def _higgsfield_input_seconds(_: dict[str, Any], hints: dict[str, Any]) -> None:
    if (video_seconds(hints) or 0) > HIGGSFIELD_MAX_INPUT_VIDEO:
        raise unsupported(
            H,
            f"Muse Video 2 on Higgsfield takes at most {HIGGSFIELD_MAX_INPUT_VIDEO} s of input video in total",
        )


def _only_auto(value: str) -> None:
    """Al continuar un video, Higgsfield siempre sigue su forma: otra relación no se cumpliría."""
    if value != "auto":
        raise unsupported(H, "Higgsfield keeps the source video's aspect ratio when continuing it")


def higgsfield() -> dict[str, Route]:
    routes = {
        mid: Route(
            H, name,
            Spec(H, name, keep=("prompt", "aspect_ratio", "image_urls"),
                 convert={"resolution": str.lower, "num_images": _one_image("Higgsfield")}),
        )
        for mid, name in ((T2I, "meta/muse-image-2.0/text-to-image"), (EDIT, "meta/muse-image-2.0/edit"))
    }  # fmt: skip
    media = ("prompt", "duration", "image_urls", "video_urls", "video_url", "audio_urls")
    for mid, mode in ((T2V, "text-to-video"), (R2V, "reference-to-video"), (V2V, "reference-to-video")):
        name = f"meta/muse-video-2.0/{mode}"
        spec = Spec(H, name, keep=media, allowed={"aspect_ratio": VIDEO_RATIOS}, fixed={"resolution": "720p"})
        routes[mid] = Route(H, name, spec, check=_higgsfield_input_seconds if mid == V2V else None)
    name = "meta/muse-video-2.0/extend"
    spec = Spec(H, name, keep=media, convert={"aspect_ratio": _only_auto}, fixed={"resolution": "720p"})
    routes[CONTINUE] = Route(H, name, spec, check=_higgsfield_input_seconds)
    return routes


# --- APIMart -------------------------------------------------------------------------------------


def _apimart_image_price(i: dict, h: dict, p: dict) -> float | None:
    return per_unit(p, f"{APIMART_IMAGE_RATE}|{i.get('resolution', '1K')}")


def _apimart_video_price(i: dict, h: dict, p: dict) -> float | None:
    return per_second(p, APIMART_VIDEO_RATE, i.get("duration"))


def _frame(_: dict, out: dict) -> dict:
    """APIMart: una sola imagen con `generation_type: frame` es el primer fotograma."""
    image = out.pop("image_url")
    return {**out, "image_urls": [image], "generation_type": "frame"}


def apimart() -> dict[str, Route]:
    p = "apimart"
    image = {
        model_id: Route(
            p, APIMART_IMAGE,
            Spec(p, APIMART_IMAGE, keep=("prompt", "image_urls", "resolution"), convert={"aspect_ratio": _omit_auto},
                 rename={"num_images": "n"}, allowed={"num_images": {1}}),
            _apimart_image_price, check=check_reference_size,
        )
        for model_id in (T2I, EDIT)
    }  # fmt: skip

    def video(extra_keep: tuple[str, ...] = (), fixed: dict | None = None, **kw: Any) -> Spec:
        return Spec(p, APIMART_VIDEO, keep=("prompt", "duration", *extra_keep), convert={"aspect_ratio": _omit_auto},
                    fixed={"resolution": "720p", "n": 1, **(fixed or {})}, **kw)  # fmt: skip

    videos = {
        T2V: video(),
        I2V: video(("image_url",), build=_frame),
        R2V: video(("image_urls",), fixed={"generation_type": "reference"}),
    }
    return {
        **image,
        **{mid: Route(p, APIMART_VIDEO, spec, _apimart_video_price, check=check_reference_size)
           for mid, spec in videos.items()},
    }  # fmt: skip


APIMART_IMAGE_MODELS = frozenset({APIMART_IMAGE})


# --- KIE -----------------------------------------------------------------------------------------

KIE_VIDEO = "muse/video-2-0"
KIE_VIDEO_RATE = "muse video 2.0, video generation, 720p"
KIE_PROMPT_MAX = 32000
KIE_MAX_INPUT_VIDEO = 30


def _kie_prompt(value: str) -> str:
    if len(value) > KIE_PROMPT_MAX:
        raise unsupported("kie", f"Muse Video 2 on KIE takes prompts up to {KIE_PROMPT_MAX} characters")
    return value


def _kie_input_seconds(_: dict[str, Any], hints: dict[str, Any]) -> None:
    if (video_seconds(hints) or 0) > KIE_MAX_INPUT_VIDEO:
        raise unsupported(
            "kie", f"Muse Video 2 on KIE takes at most {KIE_MAX_INPUT_VIDEO} s of input video in total"
        )


KIE_IMAGE = "muse/image-2-0"
KIE_IMAGE_RATE = "muse image 2.0, text to image, 1k / 2k"


def _kie_images() -> dict[str, Route]:
    p = "kie"
    spec = Spec(p, KIE_IMAGE, keep=("prompt", "aspect_ratio", "resolution"), rename={"image_urls": "images"},
                convert={"num_images": _one_image("KIE")})  # fmt: skip
    return {
        mid: Route(p, KIE_IMAGE, spec, lambda i, h, prices: per_unit(prices, KIE_IMAGE_RATE))
        for mid in (T2I, EDIT)
    }


def kie() -> dict[str, Route]:
    p = "kie"
    refs = {"aspect_ratio": "ratio", "image_urls": "reference_images", "audio_urls": "reference_audios"}
    renames = {
        T2V: {},
        R2V: {},
        V2V: {"video_urls": "reference_videos"},
        CONTINUE: {"video_url": "previous_video"},
    }
    return _kie_images() | {
        mid: Route(
            p, KIE_VIDEO,
            Spec(p, KIE_VIDEO, keep=("duration",), convert={"prompt": _kie_prompt}, rename={**refs, **extra},
                 allowed={"aspect_ratio": VIDEO_RATIOS}, fixed={"resolution": "720p"}),
            lambda i, h, prices: per_second(prices, KIE_VIDEO_RATE, i.get("duration")),
            check=_kie_input_seconds if mid == V2V else None,
        )
        for mid, extra in renames.items()
    }  # fmt: skip


# --- fal.ai --------------------------------------------------------------------------------------


def _fal_image_price(endpoint: str):
    def price(i: dict, h: dict, prices: dict) -> float | None:
        return per_unit(prices, endpoint, int(i.get("num_images", 1)))

    return price


def _fal_video_price(endpoint: str, input_video: str | None = None):
    """0,08 USD por segundo generado (y por segundo de entrada en video a video y al continuar), si fal tiene precio
    para el endpoint. Sin la duración del video de entrada, el precio queda pendiente."""

    def price(i: dict, h: dict, prices: dict) -> float | None:
        if prices.get(endpoint) is None:
            return None
        seconds = float(i.get("duration") or 5)
        if input_video:
            given = video_seconds(h)
            if given is None:
                return None
            seconds += min(given, MAX_CONTINUE_INPUT) if input_video == "continue" else given
        return round(FAL_VIDEO_USD * seconds, 4)

    return price


def fal() -> dict[str, Route]:
    p = "fal"
    refs = {"image_urls": "reference_image_urls", "audio_urls": "reference_audio_urls"}
    endpoints = {T2I: "meta/muse-image-2", EDIT: "meta/muse-image-2/edit"}
    routes = {
        mid: Route(
            p, endpoint,
            Spec(p, endpoint, keep=("prompt", "image_urls", "num_images"),
                 convert={"aspect_ratio": _omit_auto, "resolution": only_default("resolution", "1K")}),
            _fal_image_price(endpoint),
        )
        for mid, endpoint in endpoints.items()
    }  # fmt: skip
    videos = {
        T2V: ({}, ("aspect_ratio",), None),
        I2V: ({}, ("image_url",), None),
        R2V: (refs, ("aspect_ratio",), None),
        V2V: (refs, ("video_urls",), "all"),
        CONTINUE: (refs, ("video_url",), "continue"),
    }
    for mid, (rename, keep, input_video) in videos.items():
        endpoint = mid
        routes[mid] = Route(
            p, endpoint,
            Spec(p, endpoint, keep=("prompt", "duration", *keep), rename=rename, convert={"aspect_ratio": _omit_auto},
                 fixed={"resolution": "720p"}),
            _fal_video_price(endpoint, input_video),
        )  # fmt: skip
    return routes
