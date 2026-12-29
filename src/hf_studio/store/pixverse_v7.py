"""PixVerse V7 en las tiendas: texto a video, imagen a video y referencias (Fusion). Higgsfield vende los dos
primeros, más caros.

Modelo nuevo, no un canal de V6: 3 a 60 s, hasta 2K y referencias de imagen, video y audio citadas con `@nombre`.
Ambas tiendas lo estrenaron en diciembre de 2026 y cobran por segundo de salida según la resolución, con o sin
audio al mismo precio. La tarifa de lista es la misma en las dos (0,071 USD/s a 720p); APIMart aplica un 20 % de
descuento, así que suele salir más barato.

Fuentes (revisadas el 2026-12-15):
- APIMart, `POST /v1/videos/generations` con `pixverse-v7` (un id para los tres modos; el modo sale de los medios
  enviados): https://docs.apimart.ai/en/api-reference/videos/pixverse-v7/generation.md. Duración 3 a 60 s (por
  defecto 5), `480p`/`720p`/`1080p`/`2k` (por defecto 720p), `audio` apagado por defecto. Texto a video con 8
  relaciones; imagen a video con una sola imagen en `image_urls` (prompt opcional, sin `aspect_ratio`); Fusion con
  `image_references` (hasta 30), `video_references` (hasta 5, 30 s en total) y `audio_references` (hasta 5, 30 s en
  total), cada una `{url, ref_name}`, y `auto` como relación. Sin semilla, prompt negativo ni último fotograma.
  Precio: https://api.apimart.ai/api/pricing/model?model=pixverse-v7, `pixverse-v7|720P` y `|720P-audio` (iguales).
  Solo cobra la salida: «Reference clips add no billable seconds» (https://apimart.ai/model/pixverse-v7).
- KIE, API unificada (`jobs/createTask`): https://docs.kie.ai/market/pixverse/v7-text-to-video.md
  (`pixverse-v7/text-to-video`), .../v7-image-to-video.md (`pixverse-v7/image-to-video`, una imagen en
  `image_urls`) y .../v7-reference-to-video.md (`pixverse-v7/reference-to-video`, `image_references[].image_url`,
  `video_references[].video_url`, `audio_references[].audio_url`, con `ref_name`). `quality` en vez de resolución,
  `generate_audio_switch` (encendido por defecto), prompt hasta 20 000 caracteres. Precio por segundo sin recargo
  por audio: `pixverse-v7, text to video, 720p` (y `image to video`, `reference to video`). En referencias KIE cobra
  la salida más la suma de los videos de referencia (redondeada hacia arriba), hasta 90 s.
- Higgsfield (revisado el 2026-12-26), mismos ids `pixverse/v7/text-to-video` e `image-to-video` (sin referencias):
  los mismos campos, con «2K» en mayúscula y `prompt` obligatorio también con imagen. `/estimate`: 0,078125 / 0,15625 /
  0,296875 / 0,53125 USD por segundo de salida a 480p / 720p / 1080p / 2K, con audio incluido.

Esquema: la intersección. Imágenes de hasta 10 MB y 4096 px (APIMart; KIE admite 20 MB y 10 000 px en imagen a
video). Las referencias se nombran solas por orden (`image1`, `video1`, `audio1`…) para citarlas en el prompt.
"""

from __future__ import annotations

import math
from typing import Any

from ..providers.routes import Route, Spec, per_second, unsupported, video_seconds
from ._common import choice, model, prompt, url, urls

DOCS = "https://docs.kie.ai/market/pixverse/v7-{}"
RESOLUTIONS = ["480p", "720p", "1080p", "2k"]
RATIOS = ["16:9", "4:3", "3:2", "21:9", "1:1", "9:16", "3:4", "2:3"]
PROMPT_MAX = 20000
REFS_MAX_SECONDS = 30  # suma de los videos (y, aparte, de los audios) de referencia, en las dos tiendas
REF_MIN_SECONDS = 3  # por clip
T2V = "pixverse/v7/text-to-video"
I2V = "pixverse/v7/image-to-video"
R2V = "pixverse/v7/reference-to-video"
KINDS = {T2V: "text to video", I2V: "image to video", R2V: "reference to video"}
REF_FIELDS = (("image_urls", "image"), ("video_urls", "video"), ("audio_urls", "audio"))


def _models() -> list[dict[str, Any]]:
    common: dict[str, Any] = {
        "duration": {"type": "integer", "minimum": 3, "maximum": 60, "default": 5,
                     "description": "Length in seconds (3 to 60)."},
        "resolution": choice(RESOLUTIONS, "720p", "Output resolution (2k is 2K)."),
        "generate_audio": {"type": "boolean", "default": True,
                           "description": "Generate native audio synced to the picture (same price as silent)."},
    }  # fmt: skip
    base_notes = [
        "PixVerse V7 through APIMart (cheapest) or KIE; Higgsfield also sells text and image to video, at a higher price.",
        "Billed per second of output by resolution; audio costs nothing extra.",
    ]
    t2v = model(
        T2V, name="PixVerse V7", workflow="Text to video", family="pixverse-v7", output="video",
        capabilities=["text-to-video"],
        properties={"prompt": {**prompt(PROMPT_MAX, "What happens in the video: subject, scene and camera."),
                               "pattern": r"\S"},
                    **common, "aspect_ratio": choice(RATIOS, "16:9", "Output aspect ratio.")},
        required=["prompt"], docs_url=DOCS.format("text-to-video"), notes=list(base_notes),
    )  # fmt: skip
    i2v_prompt = {k: v for k, v in prompt(PROMPT_MAX, "Optional: how the image comes to life.").items()
                  if k != "minLength"}  # fmt: skip
    i2v = model(
        I2V, name="PixVerse V7", workflow="Image to video", family="pixverse-v7", output="video",
        capabilities=["image-to-video"],
        properties={"image_url": url("First frame (JPEG, PNG or WebP, up to 10 MB, sides up to 4096 px; no GIF)."),
                    "prompt": i2v_prompt, **common},
        required=["image_url"], docs_url=DOCS.format("image-to-video"),
        notes=[*base_notes, "No aspect_ratio: the output follows the image."],
    )  # fmt: skip
    r2v = model(
        R2V, name="PixVerse V7", workflow="Reference to video", family="pixverse-v7", output="video",
        capabilities=["reference-to-video"],
        properties={
            "prompt": {**prompt(PROMPT_MAX, "How to use each reference. Cite them as @image1, @video1, "
                                            "@audio1… (in order, followed by a space)."), "pattern": r"\S"},
            **common,
            "aspect_ratio": choice(["auto", *RATIOS], "auto", "Output aspect ratio; auto lets the model choose."),
            "image_urls": urls(1, 30, "Reference images (up to 30; JPEG, PNG or WebP, up to 10 MB, 4096 px). "
                                      "Cited as @image1, @image2…"),
            "video_urls": urls(1, 5, "Reference videos for camera and motion (up to 5, MP4 or MOV, 3 to 30 s each, "
                                     "30 s in total, up to 50 MB and 1920 px). Cited as @video1, @video2…"),
            "audio_urls": urls(1, 5, "Reference audio for rhythm (up to 5, MP3, M4A or WAV, 3 to 30 s each, 30 s "
                                     "in total, up to 15 MB); needs images or videos too. Cited as @audio1…"),
        },
        required=["prompt"], docs_url=DOCS.format("reference-to-video"),
        notes=[*base_notes, "Provide image_urls or video_urls; audio alone is not enough.",
               "Reference videos are billed too on KIE: output seconds plus their total length."],
    )  # fmt: skip
    r2v["input_schema"]["if"] = {"required": ["image_urls"]}
    r2v["input_schema"]["else"] = {"required": ["video_urls"]}
    return [t2v, i2v, r2v]


MODELS = _models()


def _references(provider: str, url_key: dict[str, str]):
    """`build` de Fusion: las listas de URLs pasan a `{url, ref_name}` con nombres por orden (`image1`…)."""

    def build(source: dict, out: dict) -> dict:
        if not (source.get("image_urls") or source.get("video_urls")):
            raise unsupported(provider, "PixVerse V7 references need at least one image or video")
        for field, kind in REF_FIELDS:
            values = out.pop(field, None) or []
            if values:
                out[f"{kind}_references"] = [
                    {url_key[kind]: value, "ref_name": f"{kind}{n}"} for n, value in enumerate(values, 1)
                ]
        return out

    return build


def _check_refs(provider: str):
    """Los videos y los audios de referencia suman como mucho 30 s cada uno (lo dicen las pistas medidas)."""

    def check(i: dict, hints: dict) -> None:
        for field, hint in (("video_urls", "input_video_seconds"), ("audio_urls", "input_audio_seconds")):
            seconds, clips = hints.get(hint), len(i.get(field) or ())
            if not clips or not isinstance(seconds, int | float):
                continue
            kind = field.removesuffix("_urls")
            if seconds > REFS_MAX_SECONDS:
                raise unsupported(provider, f"PixVerse V7 takes up to {REFS_MAX_SECONDS} s of reference {kind} "
                                            "in total")  # fmt: skip
            # Cada clip dura al menos 3 s: con solo la suma, una suma menor que 3 s por clip ya lo incumple.
            if seconds < REF_MIN_SECONDS * clips:
                raise unsupported(
                    provider, f"Each reference {kind} clip must last at least {REF_MIN_SECONDS} s"
                )

    return check


def _billed_seconds(i: dict, hints: dict) -> float | None:
    """Salida más la suma de los videos de referencia, redondeada hacia arriba (regla de KIE, hasta 90 s)."""
    if not i.get("video_urls"):
        return i.get("duration")
    seconds = video_seconds(hints)
    if seconds is None:
        return None
    return min(i.get("duration", 5) + math.ceil(seconds), 90)


# --- Higgsfield -------------------------------------------------------------------------------------


def _with_prompt(source: dict, out: dict) -> dict:
    if not str(source.get("prompt") or "").strip():
        raise unsupported("higgsfield", "Higgsfield needs a prompt for PixVerse V7")
    return out


def higgsfield() -> dict[str, Route]:
    p = "higgsfield"
    keep = ("prompt", "duration", "aspect_ratio", "generate_audio", "image_url")
    size = {"resolution": lambda v: v.replace("k", "K")}
    return {
        mid: Route(p, mid, Spec(p, mid, keep=keep, convert=size, build=_with_prompt)) for mid in (T2V, I2V)
    }


# --- APIMart ----------------------------------------------------------------------------------------

A = "apimart"
A_MODEL = "pixverse-v7"


def _apimart_price(i: dict, hints: dict, prices: dict) -> float | None:
    """Solo la salida: según https://apimart.ai/model/pixverse-v7, «Reference clips add no billable seconds»."""
    key = f"{A_MODEL}|{str(i.get('resolution', '720p')).upper()}{'-audio' if i.get('generate_audio') else ''}"
    return per_second(prices, key, i.get("duration"))


def apimart() -> dict[str, Route]:
    keep = ("prompt", "duration", "resolution")
    rename = {"generate_audio": "audio"}
    return {
        T2V: Route(A, A_MODEL, Spec(A, A_MODEL, keep=(*keep, "aspect_ratio"), rename=rename), _apimart_price),
        I2V: Route(A, A_MODEL,
                   Spec(A, A_MODEL, keep=keep, rename={**rename, "image_url": "image_urls"},
                        convert={"image_url": lambda v: [v]}),
                   _apimart_price),
        R2V: Route(A, A_MODEL,
                   Spec(A, A_MODEL, keep=(*keep, "aspect_ratio", "image_urls", "video_urls", "audio_urls"),
                        rename=rename,
                        build=_references(A, {"image": "url", "video": "url", "audio": "url"})),
                   _apimart_price, check=_check_refs(A)),
    }  # fmt: skip


# --- KIE --------------------------------------------------------------------------------------------

K = "kie"


def _kie_price(model_id: str):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        key = f"pixverse-v7, {KINDS[model_id]}, {i.get('resolution', '720p')}"
        return per_second(prices, key, _billed_seconds(i, hints))

    return price


def kie() -> dict[str, Route]:
    rename = {"resolution": "quality", "generate_audio": "generate_audio_switch"}
    t2v, i2v, r2v = (f"pixverse-v7/{m.rsplit('/', 1)[1]}" for m in (T2V, I2V, R2V))
    return {
        T2V: Route(K, t2v, Spec(K, t2v, keep=("prompt", "duration", "aspect_ratio"), rename=rename),
                   _kie_price(T2V)),
        I2V: Route(K, i2v,
                   Spec(K, i2v, keep=("prompt", "duration"), rename={**rename, "image_url": "image_urls"},
                        convert={"image_url": lambda v: [v]}),
                   _kie_price(I2V)),
        R2V: Route(K, r2v,
                   Spec(K, r2v, keep=("prompt", "duration", "aspect_ratio", "image_urls", "video_urls", "audio_urls"),
                        rename=rename,
                        build=_references(K, {"image": "image_url", "video": "video_url", "audio": "audio_url"})),
                   _kie_price(R2V), check=_check_refs(K)),
    }  # fmt: skip
