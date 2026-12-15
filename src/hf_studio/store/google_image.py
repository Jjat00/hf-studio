"""Imágenes de Google en las tiendas: Nano Banana (1, 2, 2.1, 2 Lite, Pro, 3) e Imagen 4. Higgsfield no los vende.

Fuentes (revisadas el 2026-10-17; Nano Banana 3 el 2026-12-15):
- APIMart (todos por `POST /v1/images/generations`, una imagen por tarea salvo Lite, `size` es la relación):
  - `gemini-2.5-flash-image-preview` (alias `nano-banana-ext`; prompt ≤ 1000, solo 1K, ≤ 14 imágenes):
    https://docs.apimart.ai/en/api-reference/images/gemini-2.5-flash/generation.md
  - `gemini-3.1-flash-image-preview` (alias `nano-banana-2-ext`; 0.5K–4K, 14 relaciones, ≤ 14 imágenes,
    `google_search` y `google_image_search`):
    https://docs.apimart.ai/en/api-reference/images/gemini-3.1-flash/generation.md
  - `gemini-nano-banana-2.1-ext` (1K/2K/4K, 14 relaciones, n = 1):
    https://docs.apimart.ai/en/api-reference/images/gemini-nano-banana-2.1/generation.md
  - `gemini-3.1-flash-lite-image-ext` (solo 1K, 11 relaciones, n 1–4):
    https://docs.apimart.ai/en/api-reference/images/gemini-3.1-flash/generation-lite.md
  - `gemini-3-pro-image-preview` (alias `nano-banana-pro-ext`; 1K/2K/4K, ≤ 14 imágenes):
    https://docs.apimart.ai/en/api-reference/images/gemini-3-pro/generation.md
  - `nano-banana-3-ext` (alias `gemini-nano-banana-3-ext`; revisado el 2026-12-15; texto o ≤ 14 `image_urls`,
    1K/2K/4K/8K, 14 relaciones más auto en `aspect_ratio` (no en `size`), `background` auto/opaque/transparent;
    sin `n`. También amplía y descompone en capas, que no se ofrecen aquí):
    https://docs.apimart.ai/en/api-reference/images/gemini-nano-banana-3/generation.md#nano-banana-3-ext
  - `imagen-4.0-apimart` salió de la tabla de precios y de la doc el 2026-12 (revisado el 2026-12-15): Imagen 4
    va solo por KIE.
  Los ids sin `-official` son los canales «estándar»/ext (no oficiales). Los `-official` y
  `gemini-nano-banana-2.1` se cobran por tokens y no tienen precio fijo en la tabla: no se ofrecen.
  Precio por imagen `<modelo>|<RES>` o `<modelo>|default` (Pro: `default` es 1K y 2K).
- KIE (API unificada `jobs/createTask`):
  - `google/nano-banana` (solo texto) y `google/nano-banana-edit` (≤ 10 `image_urls`):
    https://docs.kie.ai/market/google/nano-banana.md, https://docs.kie.ai/market/google/nano-banana-edit.md
  - `nano-banana-2` y `nano-banana-2-1` (≤ 10 `image_input`, 1K/2K/4K):
    https://docs.kie.ai/market/google/nanobanana2.md, https://docs.kie.ai/market/google/nanobanana-2-1.md
  - `nano-banana-2-lite` (`aspect_ratio` obligatorio, ≤ 10 `image_urls`, solo 1K):
    https://docs.kie.ai/market/google/nano-banana-2-lite.md
  - `nano-banana-pro` (texto o ≤ 8 `image_input`, 1K/2K/4K): https://docs.kie.ai/market/google/pro-image-to-image.md
  - `google/imagen4`, `google/imagen4-fast`, `google/imagen4-ultra` (`seed` es texto salvo en fast):
    https://docs.kie.ai/market/google/imagen4.md (y `imagen4-fast`, `imagen4-ultra`).
  - `nano-banana-3` (revisado el 2026-12-09; texto o ≤ 14 `image_input`, 1K/2K/4K/8K, 15 relaciones con auto,
    `background` auto/transparent/opaque; con transparent u opaque las referencias deben ser PNG o JPEG):
    https://docs.kie.ai/market/google/nano-banana-3.md
  - `nano-banana-3-layer-decomposition` (una `image_url` PNG o JPEG, prompt opcional ≤ 2000, 1K a 8K; devuelve
    el fondo y un PNG transparente por elemento, cuántos decide el modelo):
    https://docs.kie.ai/market/google/nano-banana-3-layer-decomposition.md
  - `nano-banana-3-upscale` (revisado el 2026-12-15; una `image_url` PNG o JPEG ≤ 50 MB, 2K/4K/8K, `output_format`
    auto/jpeg/png/webp; devuelve una imagen): https://docs.kie.ai/market/google/nano-banana-3-upscale.md
  - `nano-banana-3-segment` (revisado el 2026-12-15; una `image_url` PNG o JPEG, `objects` 1–6 de ≤ 200 caracteres
    y/o `marked_image_url`, `placement` original/centered, 1K a 8K, prompt opcional ≤ 500; devuelve un PNG
    transparente por objeto, o uno con la imagen marcada sola): https://docs.kie.ai/market/google/nano-banana-3-segment.md
  Precios `google nano banana, text-to-image`, `google nano banana edit, image-to-image`,
  `google nano banana 2, <res>`, `nano-banana-2-1, <res>`, `nano-banana-2-lite, 1k`,
  `google nano banana pro, 1/2k|4k`, `google imagen4, text-to-image, default|fast|ultra`, `nano-banana-3, <res>`
  `nano-banana-3-layer-decomposition, layer-decomposition, <res>` (este «por imagen», sin saber cuántas),
  `nano-banana-3-upscale, image-upscale, <res>` y `nano-banana-3-segment, segment, <res>` (por imagen: se sabe
  cuántas, una por objeto).
  Nano Banana 3 no está en Higgsfield; fal.ai lo vende más caro (`google/nano-banana-3`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from ..providers.routes import Route, Spec, only_default, per_unit, unsupported
from ._common import choice, model, prompt, upper, url, urls

KIE_DOCS = "https://docs.kie.ai/market/google/"
MODES = (("text-to-image", "Text to image"), ("edit", "Edit images"))

RATIOS_11 = ["auto", "1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]
RATIOS_15 = [*RATIOS_11, "1:4", "4:1", "1:8", "8:1"]
IMAGEN_RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "auto"]

APIMART_NOTE = "Unofficial APIMart channel (standard/ext): cheaper, may be less stable"
STORE_NOTE = "Google's {name}. Higgsfield does not sell it on its own: it runs on APIMart or KIE."
KIE_ONLY_NOTE = "Google's {name}. Higgsfield and APIMart do not sell it yet: it runs on KIE."
BACKGROUNDS = ["auto", "transparent", "opaque"]
# Con fondo transparente u opaco, Nano Banana 3 solo acepta referencias PNG o JPEG
NOT_PNG_OR_JPEG = (".webp", ".gif", ".avif", ".heic", ".heif", ".bmp", ".tif", ".tiff", ".svg")


def _id(family: str, mode: str) -> str:
    return f"google/{family}/{mode}"


# --- Familias Nano Banana ---------------------------------------------------------------------
# Cada una tiene un modelo de texto a imagen y uno de edición (con imágenes): en KIE, Nano Banana usa
# modelos distintos para cada modo, así que toda la familia se divide igual.

NANO_BANANA: dict[str, dict[str, Any]] = {
    "nano-banana": {
        "name": "Nano Banana",
        "docs": KIE_DOCS + "nano-banana",
        "ratios": RATIOS_11,
        "resolutions": None,  # solo 1K en las dos tiendas
        "notes": [
            "Gemini 2.5 Flash Image. Output is 1K.",
            "APIMart takes prompts up to 1,000 characters and up to 14 images; KIE up to 10 images.",
        ],
    },
    "nano-banana-2": {
        "name": "Nano Banana 2",
        "docs": KIE_DOCS + "nanobanana2",
        "ratios": RATIOS_15,
        "resolutions": ["0.5k", "1k", "2k", "4k"],
        "search": True,
        "notes": [
            "Gemini 3.1 Flash Image.",
            "0.5k, Google search grounding and more than 10 images only run on APIMart.",
        ],
    },
    "nano-banana-2.1": {
        "name": "Nano Banana 2.1",
        "docs": KIE_DOCS + "nanobanana-2-1",
        "ratios": RATIOS_15,
        "resolutions": ["1k", "2k", "4k"],
        "notes": [
            "A different model from Nano Banana 2 (Gemini 3.1 Flash Image), not an alias.",
            "More than 10 images only run on APIMart (unofficial ext channel).",
        ],
    },
    "nano-banana-2-lite": {
        "name": "Nano Banana 2 Lite",
        "docs": KIE_DOCS + "nano-banana-2-lite",
        "ratios": RATIOS_15,
        "resolutions": None,  # solo 1K
        "num_images": 4,
        "notes": [
            "Gemini 3.1 Flash Lite Image: the fastest and cheapest of the family. Output is 1K only.",
            "1:4, 4:1, 1:8 and 8:1 only run on KIE; num_images above 1 and more than 10 images only on APIMart.",
        ],
    },
    "nano-banana-3": {
        "name": "Nano Banana 3",
        "docs": KIE_DOCS + "nano-banana-3",
        "ratios": RATIOS_15,
        "resolutions": ["1k", "2k", "4k", "8k"],
        "background": True,
        "notes": [
            "Google's newest image model (December 2026): sharper text, object-level edits and up to 8K.",
            "Up to 14 reference images: up to 10 objects reproduced faithfully and 4 characters kept consistent.",
            (
                "background=transparent returns a PNG with an alpha channel (describe only the subject); on KIE, "
                "with transparent or opaque the reference images must be PNG or JPEG."
            ),
            "APIMart runs it on its unofficial ext channel (nano-banana-3-ext): cheaper, may be less stable.",
        ],
    },
    "nano-banana-pro": {
        "name": "Nano Banana Pro",
        "docs": KIE_DOCS + "pro-image-to-image",
        "ratios": RATIOS_11,
        "resolutions": ["1k", "2k", "4k"],
        "notes": [
            "Gemini 3 Pro Image: the highest quality of the family, best for text in images.",
            "KIE takes up to 8 images; APIMart up to 14.",
        ],
    },
}


def _nano_models() -> list[dict[str, Any]]:
    found = []
    for family, spec in NANO_BANANA.items():
        for mode, workflow in MODES:
            properties: dict[str, Any] = {
                "prompt": prompt(20000, "What to generate or, with images, what to change and what to keep."),
                "aspect_ratio": choice(
                    spec["ratios"], "1:1" if mode == "text-to-image" else "auto",
                    "Output aspect ratio; auto lets the model choose (with images, it follows them).",
                ),
            }  # fmt: skip
            if spec["resolutions"]:
                properties["resolution"] = choice(spec["resolutions"], "1k", "Output resolution tier.")
            if spec.get("num_images"):
                properties["num_images"] = choice(
                    list(range(1, spec["num_images"] + 1)),
                    1,
                    "Images per request (more than one only on APIMart).",
                )
            if spec.get("background"):
                properties["background"] = choice(
                    BACKGROUNDS, "auto",
                    "auto lets the model decide; transparent returns a PNG with only the subject; opaque forces a "
                    "solid background.",
                )  # fmt: skip
            if spec.get("search"):
                properties["google_search"] = {
                    "type": "boolean", "default": False,
                    "description": "Ground the image on Google web search results (APIMart only).",
                }  # fmt: skip
                properties["google_image_search"] = {
                    "type": "boolean", "default": False,
                    "description": "Also search Google Images for visual references; needs google_search.",
                }  # fmt: skip
            required = ["prompt"]
            if mode == "edit":
                properties["image_urls"] = urls(1, 14, "One to fourteen images to edit or use as references.")
                required.append("image_urls")
            entry = model(
                _id(family, mode),
                name=spec["name"],
                workflow=workflow,
                family=family,
                output="image",
                capabilities=["text-to-image"] if mode == "text-to-image" else ["edit", "image-references"],
                properties=properties,
                required=required,
                docs_url=spec["docs"],
                notes=[(KIE_ONLY_NOTE if spec.get("kie_only") else STORE_NOTE).format(name=spec["name"]),
                       *spec["notes"]],
                summary=f"{workflow} with {spec['name']} through KIE (not offered by Higgsfield)."
                if spec.get("kie_only") else None,
            )  # fmt: skip
            if spec.get("search"):
                entry["input_schema"]["allOf"] = [{
                    "if": {"required": ["google_image_search"], "properties": {"google_image_search": {"const": True}}},
                    "then": {"required": ["google_search"], "properties": {"google_search": {"const": True}}},
                }]  # fmt: skip
            found.append(entry)
    return found


# --- Imagen 4 ---------------------------------------------------------------------------------

IMAGEN: dict[str, dict[str, Any]] = {
    # variante lógica: (sufijo del id, nombre, modelo en KIE, clave de precio en KIE, `seed` como texto)
    "standard": {"path": "imagen-4", "name": "Imagen 4", "kie": "google/imagen4", "price": "default",
                 "seed_text": True},
    "fast": {"path": "imagen-4/fast", "name": "Imagen 4 Fast", "kie": "google/imagen4-fast", "price": "fast",
             "seed_text": False},
    "ultra": {"path": "imagen-4/ultra", "name": "Imagen 4 Ultra", "kie": "google/imagen4-ultra", "price": "ultra",
              "seed_text": True},
}  # fmt: skip


def _imagen_models() -> list[dict[str, Any]]:
    found = []
    for variant, spec in IMAGEN.items():
        notes = [
            f"Google's {spec['name']}. Higgsfield and APIMart do not sell it: it runs on KIE.",
            "Text to image only; one image per request.",
        ]
        found.append(
            model(
                _id(spec["path"], "text-to-image"),
                name=spec["name"],
                workflow="Text to image",
                family=f"imagen-4-{variant}" if variant != "standard" else "imagen-4",
                output="image",
                capabilities=["text-to-image"],
                properties={
                    "prompt": prompt(5000),
                    "negative_prompt": {
                        "type": "string",
                        "maxLength": 5000,
                        "description": "What to keep out of the image.",
                    },
                    "aspect_ratio": choice(
                        IMAGEN_RATIOS, "1:1", "Output aspect ratio; auto lets the model choose."
                    ),
                    "seed": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 2147483647,
                        "description": "Optional seed for reproducible results.",
                    },
                },
                required=["prompt"],
                docs_url=KIE_DOCS + spec["kie"].removeprefix("google/"),
                notes=notes,
                summary=f"Text to image with {spec['name']} through KIE (not offered by Higgsfield).",
            )
        )
    return found


# --- Nano Banana 3: descomposición en capas ----------------------------------------------------

NB3_LAYERS_ID = "google/nano-banana-3/layer-decomposition"
NB3_LAYERS_PRICE_NOTE = (
    (
        "KIE bills each returned image (the background and every layer) at the resolution tier, and the model "
        "decides how many layers there are, so the price is unknown"
    ),
)


def _nb3_layers_model() -> dict[str, Any]:
    return model(
        NB3_LAYERS_ID,
        name="Nano Banana 3",
        workflow="Layer decomposition",
        family="nano-banana-3",
        output="image",
        capabilities=["edit"],
        properties={
            "image_url": url("Image to split into layers (PNG or JPEG, up to 50 MB)."),
            "prompt": prompt(
                2000,
                "Optional: which elements to put on separate layers. Empty puts every visual element on its own.",
            ),
            "resolution": choice(["1k", "2k", "4k", "8k"], "1k", "Resolution tier of every returned layer."),
        },
        required=["image_url"],
        docs_url=KIE_DOCS + "nano-banana-3-layer-decomposition",
        notes=[
            KIE_ONLY_NOTE.format(name="Nano Banana 3"),
            (
                "Splits one image into a background with the elements removed plus one transparent PNG per element, "
                "each in its original position: stack them to rebuild the picture or edit one element alone."
            ),
            (
                "Unknown price: KIE bills every returned image (0.02 USD each at 1k, 0.09 at 8k as of 2026-12) and "
                "the number of layers is only known at the end."
            ),
        ],
        summary="Split an image into a background and transparent layers with Nano Banana 3 through KIE "
        "(not offered by Higgsfield).",
    )


# --- Nano Banana 3: ampliar y recortar objetos (solo KIE) --------------------------------------

NB3_UPSCALE_ID = "google/nano-banana-3/upscale"
NB3_SEGMENT_ID = "google/nano-banana-3/segment"
KIE_ONLY_TOOL_NOTE = "Google's Nano Banana 3. Higgsfield does not sell it: it runs on KIE."


def _nb3_tool_models() -> list[dict[str, Any]]:
    upscale = model(
        NB3_UPSCALE_ID,
        name="Nano Banana 3",
        workflow="Upscale",
        family="nano-banana-3",
        output="image",
        capabilities=["edit"],
        properties={
            "image_url": url(
                "Image to upscale: PNG or JPEG up to 50 MB, 16 to 16,384 px per side and 67,108,864 px in "
                "total (e.g. 8192 x 8192), aspect ratio 1:8 to 8:1."
            ),
            "resolution": choice(["2k", "4k", "8k"], "2k", "Target resolution tier."),
            "output_format": choice(
                ["auto", "jpeg", "png", "webp"],
                "jpeg",
                "File format of the upscaled image (auto gives JPEG).",
            ),
        },
        required=["image_url"],
        docs_url=KIE_DOCS + "nano-banana-3-upscale",
        notes=[
            KIE_ONLY_TOOL_NOTE,
            "Upscales one image to 2K, 4K or 8K keeping its composition and aspect ratio; no prompt.",
            "8K works best from a source of 2K or more; smaller sources also work but take longer.",
            "Use png to keep the transparency of a transparent PNG.",
        ],
        summary="Upscale an image to 2K, 4K or 8K with Nano Banana 3 through KIE (not offered by Higgsfield).",
    )
    segment = model(
        NB3_SEGMENT_ID,
        name="Nano Banana 3",
        workflow="Segment",
        family="nano-banana-3",
        output="image",
        capabilities=["edit"],
        properties={
            "image_url": url("Source image (PNG or JPEG, up to 50 MB)."),
            "objects": {
                "type": "array",
                "items": {"type": "string", "minLength": 1, "maxLength": 200, "pattern": r"\S"},
                "minItems": 1,
                "maxItems": 6,
                "description": (
                    "Objects to cut out, one per item (up to 6): one transparent PNG comes back per item, in "
                    "order. Describe several objects of the same kind in one item to get them in one image."
                ),
            },
            "marked_image_url": url(
                "Optional copy of the image, same size, with the target marked by a red box or circle (PNG or "
                "JPEG). Without objects, one image of the marked object comes back."
            ),
            "placement": choice(
                ["original", "centered"], "original",
                "original keeps each object at its position on a transparent canvas with the source's aspect "
                "ratio; centered crops it tightly and redraws it as a cleaner version.",
            ),
            "resolution": choice(["1k", "2k", "4k", "8k"], "1k", "Resolution tier of every returned image."),
            "prompt": prompt(500, "Optional extra instructions, e.g. leave out the reflection in the water."),
        },
        required=["image_url"],
        docs_url=KIE_DOCS + "nano-banana-3-segment",
        notes=[
            KIE_ONLY_TOOL_NOTE,
            "Cuts objects out of an image: give objects, a marked copy of the image, or both.",
            (
                "KIE bills every returned image at the resolution tier: one per item in objects, or one for the "
                "marked object alone."
            ),
        ],
        summary="Cut objects out of an image as transparent PNGs with Nano Banana 3 through KIE "
        "(not offered by Higgsfield).",
    )  # fmt: skip
    # `objects` o `marked_image_url`: sin objetos, la imagen marcada es obligatoria
    segment["input_schema"]["if"] = {"not": {"required": ["objects"]}}
    segment["input_schema"]["then"] = {"required": ["marked_image_url"]}
    return [upscale, segment]


MODELS = _nano_models() + _imagen_models() + [_nb3_layers_model(), *_nb3_tool_models()]


# --- Piezas de traducción ----------------------------------------------------------------------


def _at_most(provider: str, field: str, limit: int) -> Callable[[Any], Any]:
    """Lista de medios con un máximo en el proveedor: más elementos es `unsupported`, no se recorta."""

    def check(values: Any) -> Any:
        if values and len(values) > limit:
            raise unsupported(provider, f"{provider} takes at most {limit} {field}")
        return values or None

    return check


def _max_length(provider: str, limit: int) -> Callable[[Any], Any]:
    def check(value: Any) -> Any:
        if len(value) > limit:
            raise unsupported(provider, f"{provider} takes prompts up to {limit} characters")
        return value

    return check


def _only_true(value: Any) -> Any:
    return True if value else None


def _png_or_jpeg(provider: str, values: Any, why: str) -> None:
    """Rechaza una URL cuya extensión dice claramente que no es PNG ni JPEG (sin extensión, pasa)."""
    for value in [values] if isinstance(values, str) else values or []:
        path = urlsplit(str(value)).path.lower()
        if path.endswith(NOT_PNG_OR_JPEG):
            raise unsupported(
                provider, f"{provider}: {why} must be PNG or JPEG, not {path.rsplit('.', 1)[-1]}"
            )


def _nb3_check(provider: str) -> Callable[[dict, dict], dict]:
    def check(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
        if out.get("background", "auto") != "auto":
            _png_or_jpeg(
                provider, out.get("image_input"), "with a transparent or opaque background, reference images"
            )
        return out

    return check


def _nb3_layers_check(provider: str) -> Callable[[dict, dict], dict]:
    def check(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
        if not out.get("prompt"):  # opcional: vacío es que el modelo separe cada elemento
            out.pop("prompt", None)
        _png_or_jpeg(provider, out.get("image_url"), "the image to split")
        return out

    return check


def _nb3_images_check(provider: str, fields: tuple[str, ...]) -> Callable[[dict, dict], dict]:
    """Upscale y Segment en KIE: solo PNG o JPEG en las imágenes de entrada."""

    def check(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
        for name in fields:
            _png_or_jpeg(provider, out.get(name), name)
        return out

    return check


def _nb3_segment_check(provider: str) -> Callable[[dict, dict], dict]:
    images = _nb3_images_check(provider, ("image_url", "marked_image_url"))

    def check(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
        if not out.get("prompt"):  # opcional
            out.pop("prompt", None)
        if not out.get("objects"):
            out.pop("objects", None)
            if not out.get("marked_image_url"):
                raise unsupported(provider, f"{provider}: segment needs objects or a marked image")
        return images(source, out)

    return check


def _nb3_segment_count(source: dict[str, Any]) -> int:
    """Imágenes que devuelve Segment (y que KIE cobra): una por objeto o, sin objetos, la del marcado."""
    return len(source.get("objects") or []) or 1


# --- APIMart ----------------------------------------------------------------------------------

APIMART: dict[str, dict[str, Any]] = {
    # familia: modelo en APIMart, relaciones, resoluciones, máx. de prompt, búsqueda de Google y `n`
    "nano-banana": {"model": "gemini-2.5-flash-image-preview", "ratios": RATIOS_11, "prompt_max": 1000},
    "nano-banana-2": {"model": "gemini-3.1-flash-image-preview", "ratios": RATIOS_15,
                      "resolutions": {"0.5k", "1k", "2k", "4k"}, "search": True},
    "nano-banana-2.1": {"model": "gemini-nano-banana-2.1-ext", "ratios": RATIOS_15,
                        "resolutions": {"1k", "2k", "4k"}},
    "nano-banana-2-lite": {"model": "gemini-3.1-flash-lite-image-ext", "ratios": RATIOS_11, "num_images": True},
    "nano-banana-pro": {"model": "gemini-3-pro-image-preview", "ratios": RATIOS_11,
                        "resolutions": {"1k", "2k", "4k"}},
    # Nano Banana 3 Ext: la relación va en `aspect_ratio` (no en `size`) y admite fondo transparente u opaco
    "nano-banana-3": {"model": "nano-banana-3-ext", "ratios": RATIOS_15, "resolutions": {"1k", "2k", "4k", "8k"},
                      "ratio_field": "aspect_ratio", "background": True, "max_image_mb": 10},
}  # fmt: skip


def _max_image_size(provider: str, megabytes: int) -> Callable[[dict, dict], None]:
    """Rechaza al cotizar una imagen subida a HF Studio que pase del límite por imagen del proveedor (las
    ajenas no se miden): así el router elige otro, p. ej. KIE para Nano Banana 3 (50 MB)."""

    def check(_: dict, hints: dict) -> None:
        heaviest = hints.get("input_image_max_bytes") or 0
        if heaviest > megabytes * 1024 * 1024:
            raise unsupported(
                provider, f"Takes images up to {megabytes} MB each; one weighs {heaviest / 1048576:.1f} MB"
            )

    return check


def _apimart_price(name: str) -> Callable[[dict, dict, dict], float | None]:
    """Precio por imagen por resolución (`<modelo>|1K`) o, si la tabla no la distingue, `<modelo>|default`."""

    def price(i: dict, h: dict, p: dict) -> float | None:
        res = i.get("resolution")
        key = f"{name}|{str(res).upper()}" if res else None
        key = key if key in p else f"{name}|default"
        return per_unit(p, key, i.get("num_images", 1))

    return price


def apimart() -> dict[str, Route]:
    provider = "apimart"
    routes = {}
    for family, cfg in APIMART.items():
        name = cfg["model"]
        for mode, _ in MODES:
            convert: dict[str, Callable[[Any], Any]] = {"image_urls": _at_most(provider, "images", 14)}
            if cfg.get("search"):
                # apagados por defecto en APIMart: solo se envían encendidos
                convert |= {"google_search": _only_true, "google_image_search": _only_true}
            allowed: dict[str, Any] = {"aspect_ratio": cfg["ratios"]}
            if cfg.get("resolutions"):
                convert["resolution"] = upper
                allowed["resolution"] = cfg["resolutions"]
            if cfg.get("prompt_max"):
                convert["prompt"] = _max_length(provider, cfg["prompt_max"])
            if cfg.get("background"):
                allowed["background"] = BACKGROUNDS
            rename = {} if cfg.get("ratio_field") == "aspect_ratio" else {"aspect_ratio": "size"}
            if cfg.get("num_images"):
                rename["num_images"] = "n"
            spec = Spec(provider, name, keep=("prompt",), convert=convert, allowed=allowed, rename=rename)
            routes[_id(family, mode)] = Route(
                provider, name, spec, _apimart_price(name), official=False, notes=(APIMART_NOTE,),
                check=_max_image_size(provider, cfg["max_image_mb"]) if cfg.get("max_image_mb") else None,
            )  # fmt: skip
    return routes


APIMART_IMAGE_MODELS = frozenset(cfg["model"] for cfg in APIMART.values())


# --- KIE --------------------------------------------------------------------------------------


def _kie_res(source: dict[str, Any]) -> str:
    return str(source.get("resolution", "1k"))


def kie() -> dict[str, Route]:
    provider = "kie"
    routes: dict[str, Route] = {}
    no_search = {"google_search": only_default("google_search", False),
                 "google_image_search": only_default("google_image_search", False)}  # fmt: skip

    # Nano Banana: un modelo por modo
    for mode, name, key in (
        ("text-to-image", "google/nano-banana", "google nano banana, text-to-image"),
        ("edit", "google/nano-banana-edit", "google nano banana edit, image-to-image"),
    ):
        spec = Spec(
            provider, name, keep=("prompt",), convert={"image_urls": _at_most(provider, "images", 10)},
            allowed={"aspect_ratio": RATIOS_11},
        )  # fmt: skip
        routes[_id("nano-banana", mode)] = Route(provider, name, spec, lambda i, h, p, k=key: per_unit(p, k))

    # Nano Banana 2, 2.1 y Pro: un modelo para los dos modos, imágenes en `image_input`
    for family, name, ratios, limit, price in (
        ("nano-banana-2", "nano-banana-2", RATIOS_15, 10,
         lambda i, h, p: per_unit(p, f"google nano banana 2, {_kie_res(i)}")),
        ("nano-banana-2.1", "nano-banana-2-1", RATIOS_15, 10,
         lambda i, h, p: per_unit(p, f"nano-banana-2-1, {_kie_res(i)}")),
        ("nano-banana-pro", "nano-banana-pro", RATIOS_11, 8,
         lambda i, h, p: per_unit(p, "google nano banana pro, " + ("4k" if _kie_res(i) == "4k" else "1/2k"))),
    ):  # fmt: skip
        for mode, _ in MODES:
            spec = Spec(
                provider, name, keep=("prompt",), rename={"image_urls": "image_input"},
                convert={"image_urls": _at_most(provider, "images", limit), "resolution": upper,
                         **(no_search if family == "nano-banana-2" else {})},
                allowed={"aspect_ratio": ratios, "resolution": {"1k", "2k", "4k"}},
            )  # fmt: skip
            routes[_id(family, mode)] = Route(provider, name, spec, price)

    # Nano Banana 3: un modelo para los dos modos, hasta 8K y fondo transparente u opaco
    for mode, _ in MODES:
        spec = Spec(
            provider, "nano-banana-3", keep=("prompt", "background"), rename={"image_urls": "image_input"},
            convert={"image_urls": _at_most(provider, "images", 14), "resolution": upper},
            allowed={"aspect_ratio": RATIOS_15, "resolution": {"1k", "2k", "4k", "8k"}, "background": BACKGROUNDS},
            build=_nb3_check(provider),
        )  # fmt: skip
        routes[_id("nano-banana-3", mode)] = Route(
            provider, "nano-banana-3", spec, lambda i, h, p: per_unit(p, f"nano-banana-3, {_kie_res(i)}")
        )
    layers = Spec(
        provider, "nano-banana-3-layer-decomposition", keep=("image_url", "prompt"),
        convert={"resolution": upper}, allowed={"resolution": {"1k", "2k", "4k", "8k"}},
        build=_nb3_layers_check(provider),
    )  # fmt: skip
    routes[NB3_LAYERS_ID] = Route(
        provider,
        "nano-banana-3-layer-decomposition",
        layers,
        lambda i, h, p: None,
        notes=NB3_LAYERS_PRICE_NOTE,
    )
    upscale = Spec(
        provider, "nano-banana-3-upscale", keep=("image_url", "output_format"), convert={"resolution": upper},
        allowed={"resolution": {"2k", "4k", "8k"}}, build=_nb3_images_check(provider, ("image_url",)),
    )  # fmt: skip
    routes[NB3_UPSCALE_ID] = Route(
        provider,
        "nano-banana-3-upscale",
        upscale,
        lambda i, h, p: per_unit(p, f"nano-banana-3-upscale, image-upscale, {i.get('resolution', '2k')}"),
    )
    segment = Spec(
        provider, "nano-banana-3-segment", keep=("image_url", "objects", "marked_image_url", "placement", "prompt"),
        convert={"resolution": upper}, allowed={"resolution": {"1k", "2k", "4k", "8k"}},
        build=_nb3_segment_check(provider),
    )  # fmt: skip
    routes[NB3_SEGMENT_ID] = Route(
        provider,
        "nano-banana-3-segment",
        segment,
        lambda i, h, p: per_unit(p, f"nano-banana-3-segment, segment, {_kie_res(i)}", _nb3_segment_count(i)),
    )

    # Nano Banana 2 Lite: `aspect_ratio` obligatorio (siempre llega con el valor por defecto lógico)
    for mode, _ in MODES:
        spec = Spec(
            provider, "nano-banana-2-lite", keep=("prompt",),
            convert={"image_urls": _at_most(provider, "images", 10), "num_images": only_default("num_images", 1)},
            allowed={"aspect_ratio": RATIOS_15},
        )  # fmt: skip
        routes[_id("nano-banana-2-lite", mode)] = Route(
            provider, "nano-banana-2-lite", spec, lambda i, h, p: per_unit(p, "nano-banana-2-lite, 1k")
        )

    # Imagen 4: tres variantes; `seed` es texto en la estándar y en ultra
    for spec_ in IMAGEN.values():
        spec = Spec(
            provider, spec_["kie"], keep=("prompt", "negative_prompt"),
            convert={"seed": str} if spec_["seed_text"] else {"seed": int},
            allowed={"aspect_ratio": IMAGEN_RATIOS},
        )  # fmt: skip
        routes[_id(spec_["path"], "text-to-image")] = Route(
            provider, spec_["kie"], spec,
            lambda i, h, p, k=spec_["price"]: per_unit(p, f"google imagen4, text-to-image, {k}"),
        )  # fmt: skip
    return routes
