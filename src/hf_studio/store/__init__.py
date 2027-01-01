"""Modelos que solo ofrecen las tiendas (APIMart, KIE) y no Higgsfield: Nano Banana, GPT Image, Veo, Seedream…

Cada módulo de este paquete es una familia y exporta:

- `MODELS`: entradas con la forma del catálogo (`id`, `title`, `summary`, `workflow`, `family`, `output`,
  `capabilities`, `notes`, `docs_url`, `input_schema`). El id lógico sigue el estilo del catálogo
  (`google/nano-banana-2/text-to-image`) y no debe chocar con un id de Higgsfield.
- `apimart()` y/o `kie()`: `Routes` como las de `providers/*_routes.py`, una por id lógico de `MODELS`.
- `higgsfield()` (opcional): los modelos que Higgsfield también vende, con su id y su entrada allí. Se cotizan con su
  `/estimate`, así que esas rutas no llevan precio, y el modelo queda con `store: False`.
- Una tienda puede ser cualquier proveedor salvo Higgsfield (`apimart()`, `kie()`, `fal()`…).
- `APIMART_IMAGE_MODELS` (opcional): ids de APIMart que se envían a `/v1/images/generations`.
- `APIMART_INPUT_PRICED` (opcional): ids de APIMart que cobran las imágenes de entrada con un importe que la tabla
  general no trae; se lee del precio de cada modelo (`<id>|input:image`).
- `APIMART_PATHS` (opcional): `{id de APIMart: ruta}` para los que tienen su propia ruta de envío (Midjourney).
  El estado se lee igual, con `GET /v1/tasks/{id}`.
- `KIE_ENDPOINTS` (opcional): `{id del modelo en KIE: KIEEndpoint}` para los modelos de KIE que no usan la
  API unificada (`jobs/createTask`), como Veo o GPT-4o Image.

El catálogo los añade con `store: True`, el router no se los ofrece a Higgsfield (salvo los de `higgsfield()`) y cada tienda los recoge en
sus rutas. Así un modelo nuevo de una tienda es un módulo nuevo, sin tocar el resto.
"""

from __future__ import annotations

import importlib
import pkgutil
from functools import cache
from types import ModuleType
from typing import Any

# Modelos cuyo precio en algún proveedor depende de los píxeles de la imagen de entrada: el servidor la mide al
# cotizar (`hints["input_image_pixels"]`, api.complete_hints).
MEASURE_IMAGE = frozenset({"topaz/image-upscale", "ideogram/v4.6-dev/edit"})
# Y los que cobran por el tamaño o los fps del video de entrada: aunque el cliente ya dé la duración, el servidor
# descarga el primer video para medirlo (los demás modelos no repiten esa descarga en cada cotización). Hoy ninguno:
# lo hacía Topaz en fal.ai, cuyo endpoint nuevo no publica una tarifa (`video_tools.py`).
MEASURE_VIDEO: frozenset[str] = frozenset()
# Pistas que solo pone el servidor, midiendo: una del cliente podría bajar el precio.
MEASURED_HINTS = ("input_video_width", "input_video_height", "input_video_fps", "input_image_pixels")


@cache
def modules() -> tuple[ModuleType, ...]:
    return tuple(
        importlib.import_module(f"{__name__}.{info.name}")
        for info in sorted(pkgutil.iter_modules(__path__), key=lambda i: i.name)
        if not info.name.startswith("_")
    )


@cache
def higgsfield_routes() -> dict[str, Any]:
    """Los modelos de este paquete que Higgsfield también vende, con su id y su traducción allí."""
    return routes("higgsfield")


@cache
def models() -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for module in modules():
        for model in getattr(module, "MODELS", ()):
            if model["id"] in found:
                raise ValueError(f"store model {model['id']} is defined twice")
            # `store: False` si Higgsfield también lo hace
            found[model["id"]] = {"store": model["id"] not in higgsfield_routes(), **model}
    return found


def routes(provider: str) -> dict:
    """Rutas de una tienda para los modelos de este paquete (`provider`: apimart | kie | fal | higgsfield)."""
    merged: dict = {}
    for module in modules():
        builder = getattr(module, provider, None)
        if builder is not None:
            merged.update(builder())
    return merged


@cache
def apimart_image_models() -> frozenset[str]:
    return frozenset().union(*(getattr(m, "APIMART_IMAGE_MODELS", frozenset()) for m in modules()))


@cache
def apimart_input_priced() -> frozenset[str]:
    return frozenset().union(*(getattr(m, "APIMART_INPUT_PRICED", frozenset()) for m in modules()))


@cache
def apimart_paths() -> dict[str, str]:
    merged: dict[str, str] = {}
    for module in modules():
        merged.update(getattr(module, "APIMART_PATHS", {}))
    return merged


@cache
def kie_endpoints() -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for module in modules():
        merged.update(getattr(module, "KIE_ENDPOINTS", {}))
    return merged
