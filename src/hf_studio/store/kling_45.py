"""Kling 4.5 Preview (2026-12-14): borrador a 480p y su final a 1080p, en Higgsfield o KIE; 1080p también en fal.ai y
APIMart. Con referencias, en KIE y fal.ai.

Texto e imagen a video y el final que pasa un borrador a 1080p son de Higgsfield y están escritos a mano en
`catalog.json`; este módulo añade las rutas de fal.ai, APIMart y KIE, el modelo de referencias (que Higgsfield no tiene) y
lo que el router y la API necesitan del borrador.

Fuentes (revisadas el 2026-12-14):
- Higgsfield: https://open.higgsfield.ai/models/kling-video/v4.5-preview/text-to-video/playground (y
  `image-to-video`, `finalize-draft`). `resolution: 480p` hace un borrador, igual que `draft: true`; el final es
  `kling-video/v4.5-preview/finalize-draft` con `draft_id` = el `request_id` del borrador. `/estimate`: «Rates in USD
  per video second: 480p draft: $0.049; 1080p: $0.197», y el final cobra $0.197 por segundo del borrador. La ficha
  no dice cuánto vale el borrador: se asumen 7 días, como el de Seedance 2.5 en Higgsfield.
- fal.ai: https://fal.ai/models/kling/v4.5-preview/text-to-video/llms.txt (e `image-to-video`, `draft-to-video`).
  Desde el 2026-12-26 cobra 0,246 USD por segundo a 1080p (0,066 a 480p). Su borrador devuelve un `draft_id` en la salida (no es el id de la petición) que HF Studio no
  guarda: por eso fal.ai solo hace aquí la versión a 1080p y los borradores van a Higgsfield.
- APIMart (revisado el 2026-12-15): https://docs.apimart.ai/en/api-reference/videos/kling-v4.5-preview/generation.md
  (`kling-v4.5-preview` en `/v1/videos/generations`, la única página de este modelo en el índice
  https://docs.apimart.ai/_llms/en/api-manual.txt). Texto e imagen a video (primer fotograma y último opcional,
  `first_frame_image` y `last_frame_image`), 3 a 45 s (por defecto 5, así que la duración se envía siempre),
  `resolution` 480p o 1080p, `aspect_ratio` solo en texto a video, `prompt` obligatorio también en imagen a video,
  y el audio sale siempre con el video. Su 480p es solo una resolución: no hay `draft`, ni id de borrador, ni ruta
  para terminarlo a 1080p. Como en HF Studio 480p es un borrador que se termina en Higgsfield, un 480p de APIMart
  sería un borrador sin final: APIMart solo hace aquí la versión a 1080p, como fal.ai. Tabla pública (por segundo
  de salida): `kling-v4.5-preview|1080P` 0,1985296 USD (y `|default`, la misma), `|480P` 0,0529416. Higgsfield cobra
  0,197 a 1080p: APIMart queda de respaldo.
- KIE (revisado el 2026-12-16): https://docs.kie.ai/market/kling/v4-5-preview-text-to-video.md (e
  `v4-5-preview-image-to-video.md`). `kling-4.5-preview/text-to-video` e `image-to-video` en `/api/v1/jobs/createTask`:
  `prompt` (obligatorio en texto a video), `resolution` 480p o 1080p, `duration` 3 a 45 (sin ella cobra lo que dure el
  video, hasta 30 s: se envía siempre), `aspect_ratio` (con `auto`) solo en texto a video, y `first_frame_url` y
  `last_frame_url` en imagen a video. El audio sale siempre. Tabla pública (por segundo): «Kling 4.5 Preview, text-to-video, 1080p» 0,177 USD (y lo mismo
  en image-to-video); 480p 0,044. Subió el 2026-12-26 a 0,221 y 0,059: la más barata a 1080p es Higgsfield.
- KIE, borradores y referencias (revisado el 2026-12-26):
  https://docs.kie.ai/market/kling/v4-5-preview-reference-to-video.md y `v4-5-preview-draft-to-video.md`. `draft: true` (siempre
  480p) hace en los tres modos un borrador que `kling-4.5-preview/draft-to-video` pasa a 1080p con `draft_task_id` = su
  `taskId`, durante 14 días y a 0,221 USD por segundo. Referencias: 1 a 9 `image_urls`, que el prompt cita `@image_1` (con
  guion bajo; `@image1` sería texto) y que un borrador debe citar todas; seis relaciones, sin `auto`; prompt de hasta 20.000
  caracteres en todos los modos. APIMart no tiene referencias.
- fal.ai, referencias (revisado el 2026-12-26): https://fal.ai/models/kling/v4.5-preview/reference-to-video/llms.txt. Los
  mismos campos; acepta `@Image1` y `@image_1`.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from ..providers.routes import Route, Spec, per_second, unsupported
from ._common import choice, model, prompt, urls

FAMILY = "kling-video/v4.5-preview"
NAME = "Kling 4.5 Preview"
TEXT = f"{FAMILY}/text-to-video"
IMAGE = f"{FAMILY}/image-to-video"
REFERENCE = f"{FAMILY}/reference-to-video"
BASES = (TEXT, IMAGE, REFERENCE)
FINAL_ID = f"{FAMILY}/finalize-draft"
HIGGSFIELD_FINAL = FINAL_ID  # el mismo id en Higgsfield, con `draft_id` en vez de `draft_generation_id`
EXPIRES = {"higgsfield": timedelta(days=7), "kie": timedelta(days=14)}
FINAL_USD = 0.197  # por segundo del borrador (Higgsfield, 2026-12-26)
FAL_1080P_USD = 0.246
FAL_RATES = {0.066, 0.246}  # tarifas publicadas por segundo: la de fal debe ser una de ellas
FAL_TEXT = "kling/v4.5-preview/text-to-video"
FAL_IMAGE = "kling/v4.5-preview/image-to-video"
FAL_REFERENCE = "kling/v4.5-preview/reference-to-video"
APIMART = "kling-v4.5-preview"
KIE_TEXT = "kling-4.5-preview/text-to-video"
KIE_IMAGE = "kling-4.5-preview/image-to-video"
KIE_REFERENCE = "kling-4.5-preview/reference-to-video"
KIE_FINAL = "kling-4.5-preview/draft-to-video"
KIE_PROMPT_MAX = 20000
IMAGE_MENTION = re.compile(r"@image[ _]?(\d+)\b", re.IGNORECASE)

MODELS = [
    model(
        REFERENCE, name=NAME, workflow="Reference to video", family="kling-4-5", output="video",
        capabilities=["image-references", "reference-to-video"],
        properties={
            "prompt": prompt(KIE_PROMPT_MAX, "Scene, action and camera; cite every image as @Image1, @Image2…"),
            "image_urls": urls(1, 9, "One to nine reference images: characters, props, places or products (JPG or PNG, "
                                     "300 px or more per side, up to 30 MB)."),
            "duration": {"type": "integer", "minimum": 3, "maximum": 45, "default": 10,
                         "description": "Output seconds, 3 to 45."},
            "resolution": choice(["480p", "1080p"], "1080p", "480p makes a cheap draft you can finish at 1080p later."),
            "aspect_ratio": choice(["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "16:9", "Output aspect ratio."),
        },
        required=["prompt", "image_urls"], docs_url="https://docs.kie.ai/market/kling/v4-5-preview-reference-to-video",
        summary="Kling 4.5 Preview with up to 9 reference images: 3 to 45 s with sound, through KIE or fal.ai.",
        notes=[
            "Through KIE or fal.ai (Higgsfield and APIMart do not offer references on Kling 4.5).",
            "Price per second of output (2026-12-26): KIE $0.221 at 1080p and $0.059 for a 480p draft; fal.ai $0.246.",
            ("resolution 480p makes a draft on KIE; to get the same scene at 1080p, run kling-video/v4.5-preview/"
             "finalize-draft with its generation id within 14 days."),
        ],
    ),
]  # fmt: skip


def is_draft(model_id: str, arguments: dict[str, Any] | None) -> bool:
    """Un borrador es Kling 4.5 Preview a 480p (o con `draft: true`, como lo acepta Higgsfield)."""
    args = arguments or {}
    return model_id in BASES and (args.get("resolution") == "480p" or args.get("draft") is True)


def _only_1080p(logical: dict[str, Any], hints: dict[str, Any]) -> None:
    if logical.get("resolution") != "1080p":
        raise unsupported(
            "fal", "fal.ai drafts can't be finished here yet; 480p drafts run on Higgsfield or KIE"
        )


def _kie_build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    """A 480p, KIE hace un borrador que se puede terminar; las referencias se citan `@image_N`."""
    text = out.get("prompt") or ""
    if len(text) > KIE_PROMPT_MAX:
        raise unsupported("kie", f"KIE takes prompts of up to {KIE_PROMPT_MAX:,} characters for {NAME}")
    draft = source.get("resolution") == "480p"
    if images := source.get("image_urls"):
        out["prompt"] = IMAGE_MENTION.sub(r"@image_\1", text)
        cited = {int(n) for n in IMAGE_MENTION.findall(text)}
        if draft and (missing := [n for n in range(1, len(images) + 1) if n not in cited]):
            raise unsupported("kie", f"A draft's prompt must cite every image; add @Image{missing[0]}")
    return {**out, "draft": True} if draft else out


def _apimart_check(logical: dict[str, Any], hints: dict[str, Any]) -> None:
    if logical.get("resolution", "1080p") != "1080p":
        raise unsupported(
            "apimart", "APIMart's 480p can't be finished at 1080p; 480p drafts run on Higgsfield or KIE"
        )
    if not logical.get("prompt"):
        raise unsupported("apimart", "APIMart needs a prompt for Kling 4.5 Preview")


def _price(endpoint: str):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        unit = prices.get(endpoint)
        if unit is None or not any(abs(unit - known) < 0.0005 for known in FAL_RATES):
            return None
        return round(FAL_1080P_USD * int(i.get("duration") or 10), 4)

    return price


def fal() -> dict[str, Route]:
    notes = ("fal.ai makes the 1080p version only; 480p drafts go to Higgsfield or KIE",)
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
        REFERENCE: Route(
            "fal", FAL_REFERENCE,
            Spec("fal", FAL_REFERENCE, keep=("prompt", "image_urls", "duration", "resolution", "aspect_ratio")),
            _price(FAL_REFERENCE), notes=notes, check=_only_1080p,
        ),
    }  # fmt: skip


def _apimart_price(i: dict, hints: dict, prices: dict) -> float | None:
    return per_second(prices, f"{APIMART}|1080P", int(i.get("duration") or 10))


def apimart() -> dict[str, Route]:
    notes = ("APIMart makes the 1080p version only, always with audio; 480p drafts go to Higgsfield or KIE",)
    keep = ("prompt", "duration", "resolution")
    defaults = {"duration": 10}  # 10 s como Higgsfield, no los 5 de APIMart
    return {
        TEXT: Route(
            "apimart", APIMART, Spec("apimart", APIMART, keep=(*keep, "aspect_ratio"), defaults=defaults),
            _apimart_price, notes=notes, check=_apimart_check,
        ),
        IMAGE: Route(
            "apimart", APIMART,
            Spec("apimart", APIMART, keep=keep, defaults=defaults,
                 rename={"image_url": "first_frame_image", "end_image_url": "last_frame_image"}),
            _apimart_price, notes=notes, check=_apimart_check,
        ),
    }  # fmt: skip


def _kie_price(mode: str):
    def price(i: dict, hints: dict, prices: dict) -> float | None:
        row = f"kling 4.5 preview, {mode}, {i.get('resolution', '1080p')}"
        return per_second(prices, row, int(i.get("duration") or 10))

    return price


def _kie_final(logical: dict[str, Any], explicit: frozenset[str] | None = None) -> dict[str, Any]:
    """El borrador ya resuelto por el router (`hints["draft"]`, copiado en la entrada al traducir)."""
    draft = logical.get("draft_generation_id")
    if not isinstance(draft, dict) or not draft.get("task_id"):
        raise unsupported("kie", f"The draft could not be resolved; pick a completed {NAME} draft")
    return {"draft_task_id": draft["task_id"]}


def _kie_final_price(i: dict, hints: dict, prices: dict) -> float | None:
    return per_second(
        prices, "kling 4.5 preview, draft-to-video, 1080p", (hints.get("draft") or {}).get("duration")
    )


def kie() -> dict[str, Route]:
    notes = ("KIE always adds audio; its 480p drafts can be finished at 1080p within 14 days",)
    keep = ("prompt", "duration", "resolution")
    defaults = {"duration": 10}  # sin duración, KIE cobra lo que dure el video (hasta 30 s)

    def route(name: str, extra: tuple[str, ...] = (), rename: dict[str, str] | None = None) -> Route:
        spec = Spec("kie", name, keep=(*keep, *extra), rename=rename, defaults=defaults, build=_kie_build)
        return Route("kie", name, spec, _kie_price(name.rsplit("/", 1)[1]), notes=notes)

    return {
        TEXT: route(KIE_TEXT, ("aspect_ratio",)),
        IMAGE: route(KIE_IMAGE, rename={"image_url": "first_frame_url", "end_image_url": "last_frame_url"}),
        REFERENCE: route(KIE_REFERENCE, ("aspect_ratio", "image_urls")),
        FINAL_ID: Route(
            "kie", KIE_FINAL, _kie_final, _kie_final_price, notes=("Same scene as the draft at 1080p",)
        ),
    }
