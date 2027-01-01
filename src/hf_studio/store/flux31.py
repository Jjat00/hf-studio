"""FLUX 3.1 de Black Forest Labs (2026-12) en fal.ai y APIMart: video con sonido e imagen, con su versión Fast.

Higgsfield y KIE se quedan en FLUX 3 (`flux.py`). Fuentes (revisadas el 2026-12-18), el `llms.txt` de cada
modelo, p. ej. https://fal.ai/models/blackforestlabs/flux-3.1/text-to-video/llms.txt:

- Video, `blackforestlabs/flux-3.1/{text,image,reference}-to-video` y `.../fast/...`: 5 a 20 s, 720p nativo y 1080p,
  1440p y 2160p con el escalador de video; nueve relaciones. Las referencias (1 a 8 entre imágenes, videos y audios) se
  citan «image 1», «video 1», «audio 1» y no se cobran. Precio por segundo según la resolución (`VIDEO_USD`). Hay una
  oferta de lanzamiento: 50 % hasta el 2026-12-23 08:00 UTC y 25 % hasta el 2027-01-06. La API de precios da la tarifa
  vigente a 720p, así que su proporción con la de lista da el descuento de todas; si no es 100, 75 o 50 %, no se adivina.
- Imagen, `.../text-to-image` y `.../edit-image` (hasta 10 referencias, sin recargo): 1k, 2k y 4k (`IMAGE_USD`).
  Del 2026-12-26 al 31 la API de precios dio también el 25 % de descuento en imagen; el 2027-01-01 volvió a la lista.
- APIMart (revisado el 2026-12-26), `flux-3.1-video` en `/v1/videos/generations` y `flux-3.1-image` en
  `/v1/images/generations`: https://docs.apimart.ai/en/api-reference/videos/flux-3.1-video/generation.md. Un solo id con `mode`
  quality o fast. Video: `resolution` hd, fhd, qhd o uhd (720p a 4K), `first_frame_image` o referencias (hasta 8). Imagen:
  `resolution` 1MP, 4MP y 16MP (los 1k, 2k y 4k de fal), hasta 10 `image_urls`, `match_first_image` como el `auto` de editar
  de fal, y sin expansión del prompt. Tabla pública con las mismas tarifas de lista de fal, sin la oferta: en video es más
  cara hasta el 2027-01-06 y sirve de respaldo.
No se exponen `bounding_boxes`, `safety_tolerance` ni la duración `auto` (no se puede cotizar).
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, only_default, per_second, per_unit, unsupported
from ._common import choice, model, prompt, url, urls

P = "fal"
VENDOR = "black-forest-labs"
BASE = "blackforestlabs/flux-3.1"
NOTE = "Through fal.ai or APIMart (Higgsfield and KIE have FLUX 3)."
RESOLUTIONS = ["720p", "1080p", "1440p", "2160p"]
VIDEO_RATIOS = ["auto", "16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "9:21", "2:1"]
IMAGE_RATIOS = ["auto", "1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "5:4", "4:5", "7:5", "5:7", "21:9",
                "2:1", "1:2"]  # fmt: skip
# Tarifas de lista por segundo a 720p, 1080p, 1440p y 4K: (Fast, referencias) → USD.
VIDEO_USD = {
    (False, False): (0.12, 0.22, 0.28, 0.41),
    (False, True): (0.13, 0.23, 0.30, 0.44),
    (True, False): (0.10, 0.20, 0.26, 0.39),
    (True, True): (0.11, 0.21, 0.28, 0.42),
}
DISCOUNTS = (1.0, 0.75, 0.5)
IMAGE_USD = {False: {"1k": 0.03, "2k": 0.06, "4k": 0.28}, True: {"1k": 0.015, "2k": 0.04, "4k": 0.11}}
MAX_REFERENCES = 8
VIDEO_MODES = ("text-to-video", "image-to-video", "reference-to-video")
IMAGE_MODES = {"text-to-image": "text-to-image", "edit": "edit-image"}  # modo del catálogo → endpoint de fal


def _id(mode: str, fast: bool) -> str:
    return f"{VENDOR}/flux-3.1{'-fast' if fast else ''}/{mode}"


def _endpoint(mode: str, fast: bool) -> str:
    return f"{BASE}/{'fast/' if fast else ''}{mode}"


def _dollars(values: Any) -> str:
    return ", ".join(f"${v:g}" for v in values)


def _models() -> list[dict[str, Any]]:
    found = []
    for fast in (False, True):
        tier = " Fast" if fast else ""
        for mode in VIDEO_MODES:
            workflow = mode.replace("-", " ").capitalize()
            refs = mode == "reference-to-video"
            rates = _dollars(VIDEO_USD[fast, refs])
            offer = "launch offer: 50% off until Dec 23, 2026, then 25% off until Jan 6, 2027"
            notes = [NOTE, f"Per second at 720p, 1080p, 1440p and 4K: {rates} ({offer})."]
            props: dict[str, Any] = {
                "prompt": prompt(None, "Subjects, action, camera and sound."),
                "duration": {"type": "integer", "minimum": 5, "maximum": 20, "default": 5,
                             "description": "Length in seconds."},
                "resolution": choice(RESOLUTIONS, "720p", "Above 720p the video is upscaled by FLUX."),
                "aspect_ratio": choice(VIDEO_RATIOS, "auto" if mode != "text-to-video" else "16:9",
                                       "Output aspect ratio; auto follows the prompt and the inputs."),
            }  # fmt: skip
            required, capabilities = ["prompt"], [mode]
            if mode == "image-to-video":
                props["image_url"] = url("First frame of the video.")
                required.append("image_url")
            elif refs:
                props["prompt"] = prompt(
                    None, 'What happens; cite references as "image 1", "video 1", "audio 1".'
                )
                props["image_urls"] = urls(1, 8, "Reference images.")
                props["video_urls"] = urls(1, 8, "Reference MP4 clips (only the first 20 s are used).")
                props["audio_urls"] = urls(1, 8, "Reference audio (only the first 20 s are used).")
                capabilities = ["audio-input", "image-references", mode, "video-input"]
                notes.append("1 to 8 references in total (images, videos and audio); they are not billed.")
            entry = model(
                _id(mode, fast), name=f"FLUX 3.1 Video{tier}", workflow=workflow,
                family=f"flux-3.1-video{'-fast' if fast else ''}", output="video", capabilities=capabilities,
                properties=props, required=required, docs_url=f"https://fal.ai/models/{_endpoint(mode, fast)}",
                summary=f"{workflow} with sound, 5 to 20 s up to 4K, with Black Forest Labs' FLUX 3.1{tier}.", notes=notes,
            )  # fmt: skip
            if refs:
                entry["input_schema"]["if"] = {"required": ["image_urls"]}
                entry["input_schema"]["else"] = {
                    "if": {"required": ["video_urls"]},
                    "else": {"required": ["audio_urls"]},
                }
            found.append(entry)
        for mode, endpoint in IMAGE_MODES.items():
            edit = mode == "edit"
            props = {
                "prompt": prompt(None, "What to change; cite the images as image 1, image 2." if edit
                                 else "What to generate."),
                "resolution": choice(["1k", "2k", "4k"], "1k", "Output resolution."),
                "aspect_ratio": choice(IMAGE_RATIOS, "auto", "Output aspect ratio; auto follows the first image."
                                       if edit else "Output aspect ratio; auto lets the model decide."),
                "enable_prompt_expansion": {"type": "boolean", "default": False,
                                            "description": "Expand the prompt, keeping its intent."},
                "output_format": choice(["jpeg", "png"], "jpeg", "File format."),
            }  # fmt: skip
            if edit:
                props["image_urls"] = urls(1, 10, "One to ten images (256 px or more per side).")
            found.append(
                model(
                    _id(mode, fast), name=f"FLUX 3.1{tier}", workflow="Edit" if edit else "Text to image",
                    family=f"flux-3.1{'-fast' if fast else ''}", output="image",
                    capabilities=["edit", "image-references"] if edit else ["text-to-image"], properties=props,
                    required=["prompt", "image_urls"] if edit else ["prompt"],
                    docs_url=f"https://fal.ai/models/{_endpoint(endpoint, fast)}",
                    summary=("Edits or combines up to 10 images" if edit else "Images up to 4K")
                    + f" with Black Forest Labs' FLUX 3.1{tier}.",
                    notes=[NOTE, f"Per image at 1k, 2k and 4k: {_dollars(IMAGE_USD[fast].values())}."],
                )
            )  # fmt: skip
    return found


MODELS = _models()


def _discount(unit: float, listed: float) -> float | None:
    """La parte de la tarifa de lista que cobra fal hoy (1, 0,75 o 0,5), o None si no es una conocida."""
    return next((d for d in DISCOUNTS if abs(unit - listed * d) < 0.0005), None)


def _video_price(endpoint: str, rates: tuple[float, ...]):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        unit, seconds = prices.get(endpoint), i.get("duration")
        if unit is None or not seconds:
            return None
        discount = _discount(unit, rates[0])
        if discount is None:
            return None
        return round(rates[RESOLUTIONS.index(i.get("resolution", "720p"))] * discount * seconds, 4)

    return price


def _image_price(endpoint: str, rates: dict[str, float]):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        unit = prices.get(endpoint)
        discount = None if unit is None else _discount(unit, rates["1k"])
        return None if discount is None else round(rates[i.get("resolution", "1k")] * discount, 5)

    return price


def _references(provider: str):
    def check(source: dict[str, Any], hints: dict[str, Any]) -> None:
        if sum(len(source.get(k) or []) for k in ("image_urls", "video_urls", "audio_urls")) > MAX_REFERENCES:
            raise unsupported(provider, f"FLUX 3.1 takes at most {MAX_REFERENCES} references in total")

    return check


def fal() -> dict[str, Route]:
    routes = {}
    media = ("image_url", "image_urls", "video_urls", "audio_urls")
    for fast in (False, True):
        for mode in VIDEO_MODES:
            endpoint, refs = _endpoint(mode, fast), mode == "reference-to-video"
            routes[_id(mode, fast)] = Route(
                P, endpoint, Spec(P, endpoint, keep=("prompt", "duration", "resolution", "aspect_ratio", *media)),
                _video_price(endpoint, VIDEO_USD[fast, refs]), check=_references(P) if refs else None,
            )  # fmt: skip
        for mode, name in IMAGE_MODES.items():
            endpoint = _endpoint(name, fast)
            routes[_id(mode, fast)] = Route(
                P, endpoint,
                Spec(P, endpoint, keep=("prompt", "resolution", "aspect_ratio", "enable_prompt_expansion",
                                        "output_format", "image_urls")),
                _image_price(endpoint, IMAGE_USD[fast]),
            )  # fmt: skip
    return routes


# --- APIMart -------------------------------------------------------------------------------------

A = "apimart"
APIMART_VIDEO, APIMART_IMAGE = "flux-3.1-video", "flux-3.1-image"
APIMART_IMAGE_MODELS = frozenset({APIMART_IMAGE})
APIMART_TIERS = {"720p": "hd", "1080p": "fhd", "1440p": "qhd", "2160p": "uhd"}
APIMART_PIXELS = {"1k": "1MP", "2k": "4MP", "4k": "16MP"}


def apimart() -> dict[str, Route]:
    routes = {}
    for fast in (False, True):
        fixed = {"mode": "fast" if fast else "quality"}
        rate = fixed["mode"].upper()
        for mode in VIDEO_MODES:
            refs = mode == "reference-to-video"

            def video_price(
                i: dict, h: dict, p: dict, row: str = f"{rate}{'-REF' if refs else ''}"
            ) -> float | None:
                tier = APIMART_TIERS[i.get("resolution", "720p")].upper()
                return per_second(p, f"{APIMART_VIDEO}|{row}-{tier}", i.get("duration"))

            routes[_id(mode, fast)] = Route(
                A, APIMART_VIDEO,
                Spec(A, APIMART_VIDEO, keep=("prompt", "duration", "aspect_ratio", "image_urls", "video_urls", "audio_urls"),
                     convert={"resolution": APIMART_TIERS.get}, rename={"image_url": "first_frame_image"}, fixed=fixed),
                video_price, check=_references(A) if refs else None,
            )  # fmt: skip
        for mode in IMAGE_MODES:
            auto = "match_first_image" if mode == "edit" else "auto"

            def image_price(i: dict, h: dict, p: dict, row: str = rate) -> float | None:
                return per_unit(p, f"{APIMART_IMAGE}|{row}-{APIMART_PIXELS[i.get('resolution', '1k')]}")

            def ratio(value: str, auto: str = auto) -> str:
                return auto if value == "auto" else value

            routes[_id(mode, fast)] = Route(
                A, APIMART_IMAGE,
                Spec(A, APIMART_IMAGE, keep=("prompt", "output_format", "image_urls"), fixed=fixed,
                     convert={"resolution": APIMART_PIXELS.get, "aspect_ratio": ratio,
                              "enable_prompt_expansion": only_default("enable_prompt_expansion", False)}),
                image_price,
            )  # fmt: skip
    return routes
