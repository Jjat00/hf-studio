"""Midjourney (Imagine) en APIMart. KIE no lo vende.

Fuente (revisada el 2026-12-30): https://docs.apimart.ai/en/api-reference/images/midjourney/imagine.md y
.../midjourney/query.md. Se envía a `POST /v1/midjourney/generations` (la ruta inyecta `model=midjourney`) con
campos estructurados que ganan a las banderas del prompt; el estado se lee con `GET /v1/tasks/{id}`, que
devuelve las cuatro imágenes recortadas en `result.images`. Precio por tarea:
`midjourney|imagine-<v|niji><versión>[-fast|-turbo]` (sin sufijo = relax). En v8.x y Niji 8, `turbo` corre y se cobra
como `fast` (lo dice la doc, aunque la tabla siga listando `-turbo` de v8.x). Niji 8 (2026-12-06) no acepta
`cref`, `dref`, `stop` ni `quality`, que esta ruta no envía. v8.2 rechaza `style: raw` y pide `raw: true`.
V9 (2026-12-30) solo corre en `fast` (`turbo` se trata igual y `relax` es HTTP 400), no tiene niji y estrena `thinking`
(escenas complejas) y `hd` nativo, que se combinan: `imagine-v9[-hd][-thinking]-fast`, 0,05 / 0,10 / 0,125 / 0,175 USD.
`hd` también existe en 8.x y Niji 8, pero la tabla no publica su precio: aquí solo se ofrece con V9.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, per_unit, unsupported
from ._common import choice, model, prompt, urls

DOCS = "https://docs.apimart.ai/en/api-reference/images/midjourney/imagine"
VERSIONS = ["9", "8.2", "8.1", "7", "6.1", "5.2", "5.1", "niji 8", "niji 7", "niji 6"]
# Turbo corre y se cobra como fast en estas versiones.
TURBO_AS_FAST = {"9", "8.2", "8.1", "niji 8"}
RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9", "9:21", "5:4", "4:5"]
MODEL_ID = "midjourney/imagine/text-to-image"

MODELS = [
    model(
        MODEL_ID,
        name="Midjourney",
        workflow="Text to image",
        family="midjourney",
        output="image",
        capabilities=["text-to-image", "image-references"],
        properties={
            "prompt": prompt(description="What to generate. Structured fields below override --flags in it."),
            "version": choice(VERSIONS, "7", "Midjourney version; niji versions are the anime models."),
            "aspect_ratio": choice(RATIOS, "1:1", "Output aspect ratio (--ar)."),
            "speed": choice(
                ["relax", "fast", "turbo"], "fast", "Queue speed: relax is cheaper but can wait much longer."
            ),
            "stylize": {
                "type": "integer",
                "minimum": 0,
                "maximum": 1000,
                "description": "Stylization (--s).",
            },
            "chaos": {
                "type": "integer",
                "minimum": 0,
                "maximum": 100,
                "description": "Variety between the four images (--c).",
            },
            "weird": {
                "type": "integer",
                "minimum": 0,
                "maximum": 3000,
                "description": "Unusual aesthetics (--w).",
            },
            "raw": {
                "type": "boolean",
                "default": False,
                "description": "Raw style: less Midjourney beautification.",
            },
            "thinking": {
                "type": "boolean",
                "default": False,
                "description": "Version 9 only: better for many elements or complex layouts; costs more.",
            },
            "hd": {
                "type": "boolean",
                "default": False,
                "description": "Version 9 only: native HD; costs more.",
            },
            "seed": {"type": "integer", "minimum": 0, "maximum": 4294967295, "description": "Seed (--seed)."},
            "negative_prompt": {"type": "string", "description": "What to avoid (--no)."},
            "image_urls": urls(0, 5, "Optional images that guide the result (image prompts)."),
        },
        required=["prompt"],
        docs_url=DOCS,
        notes=[
            "Midjourney returns four images per task (the four tiles of its grid).",
            "Runs only on APIMart. relax is the cheapest speed but may queue for a long time.",
            "Version 9 has no relax speed: $0.05 per task, $0.10 in HD, $0.125 with thinking and $0.175 with both.",
        ],
    )
]


def _version(value: str) -> str | None:
    return None if value.startswith("niji") else value


def _build(source: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    version = source.get("version", "7")
    if version.startswith("niji"):
        out["niji"] = True
        out["version"] = version.removeprefix("niji ")
    extras = {k: True for k in ("thinking", "hd") if out.pop(k, False)}
    if version == "9":
        if source.get("speed") == "relax":
            raise unsupported("apimart", "Midjourney 9 has no relax speed")
        out["speed"] = "fast"
        out.update(extras)
    elif extras:
        raise unsupported("apimart", f"{' and '.join(extras)} needs Midjourney version 9")
    if out.pop("raw", False):
        if version in {"9", "8.2", "niji 8"}:
            out["raw"] = True
        else:
            out["style"] = "raw"
    return out


def _price(i: dict[str, Any], h: dict[str, Any], p: dict[str, float]) -> float | None:
    version = str(i.get("version", "7"))
    tag = f"niji{version.removeprefix('niji ')}" if version.startswith("niji") else f"v{version}"
    speed = i.get("speed", "fast")
    if speed == "turbo" and version in TURBO_AS_FAST:
        speed = "fast"
    if version == "9":
        tag += "".join(f"-{k}" for k in ("hd", "thinking") if i.get(k))
    return per_unit(p, f"midjourney|imagine-{tag}" + ("" if speed == "relax" else f"-{speed}"))


def apimart() -> dict[str, Route]:
    provider = "apimart"
    spec = Spec(
        provider, "midjourney",
        keep=("prompt", "speed", "stylize", "chaos", "weird", "seed", "negative_prompt", "image_urls", "raw",
              "thinking", "hd"),
        rename={"aspect_ratio": "size"},
        convert={"version": _version},
        build=_build,
    )  # fmt: skip
    return {MODEL_ID: Route(provider, "midjourney", spec, _price)}


APIMART_PATHS = {"midjourney": "/v1/midjourney/generations"}
