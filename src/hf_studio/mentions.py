"""`@nombre` en el prompt de una petición: lo convierte en lo que entiende el modelo, igual que el compositor de la UI.

Un agente externo (Codex, un script) escribe «@jake camina por @bodega» y pide `POST /v1/elements/resolve`. Para cada
elemento citado:
- Kling 3.0 (`kling-video/v3.0/…`, campo `elements`): su id `el_…` va a `elements` y `@nombre` se queda en el prompt
  (APIMart y KIE lo citan así).
- Cualquier otro modelo con un campo de imágenes de referencia: sus imágenes se añaden a ese campo detrás de las que
  ya había, y la mención pasa a «jake <<<image_N>>>» en Cinema Studio (N = su primera imagen en el campo) o a
  «jake (descripción)» en el resto, como `elementMention` en `web/src/components/studio/element-refs.tsx`.
- Sin campo de referencias: solo la descripción, con un aviso.

Es puro: recibe los elementos ya leídos y con URLs vigentes, y no toca la base de datos.
"""

from __future__ import annotations

import re
from typing import Any

# @nombre como lo guarda `elements.check_name`; @imagen1, @video2… son las referencias adjuntas de la UI, no elementos.
MENTION_RE = re.compile(r"(?<![\w@])@([A-Za-z][A-Za-z0-9_]{1,31})(?![\w])")
REF_WORD_RE = re.compile(r"^(imagen|image|video|audio)\d+$", re.IGNORECASE)
# Campos de referencias de imagen por orden de preferencia; si no hay ninguno, el primer `*image*_urls`.
IMAGE_FIELDS = ("image_urls", "reference_image_urls", "input_images")
KLING_ELEMENTS_PREFIX = "kling-video/v3.0/"


def mentioned_names(prompt: Any) -> list[str]:
    """Nombres citados con @ en el prompt, en minúsculas, sin repetir y en orden de aparición."""
    if not isinstance(prompt, str):
        return []
    seen: list[str] = []
    for match in MENTION_RE.finditer(prompt):
        name = match.group(1).lower()
        if not REF_WORD_RE.match(name) and name not in seen:
            seen.append(name)
    return seen


def image_field(schema: dict) -> tuple[str, int | None] | None:
    """El campo de imágenes de referencia del modelo (una lista de URLs) y su máximo, o None."""
    props = schema.get("properties") or {}

    def is_list(key: str) -> bool:
        prop = props.get(key) or {}
        return prop.get("type") == "array" or "array" in (prop.get("type") or [])

    for key in IMAGE_FIELDS:
        if key in props and is_list(key):
            return key, props[key].get("maxItems")
    for key, prop in props.items():
        if key.endswith("_urls") and "image" in key and is_list(key):
            return key, prop.get("maxItems")
    return None


def uses_kling_elements(model_id: str, schema: dict) -> bool:
    return model_id.startswith(KLING_ELEMENTS_PREFIX) and "elements" in (schema.get("properties") or {})


def apply(
    model_id: str, schema: dict, input: dict, elements: dict[str, dict]
) -> tuple[dict, list[dict], list[str]]:
    """Devuelve `(entrada nueva, elementos usados, avisos)`. `elements`: `{nombre: {id, name, category, description,
    image_urls}}` de los citados que existen; los demás @ quedan como están, con un aviso."""
    out = dict(input)
    prompt = out.get("prompt")
    names = mentioned_names(prompt)
    warnings: list[str] = []
    used: list[dict] = []
    if not names:
        return out, used, warnings
    missing = [n for n in names if n not in elements]
    if missing:
        warnings.append(
            "No element named "
            + ", ".join(f"@{n}" for n in missing)
            + "; left as written (list_elements shows them)"
        )
    found = [elements[n] for n in names if n in elements]
    if not found:
        return out, used, warnings

    replacement: dict[str, str] = {}
    if uses_kling_elements(model_id, schema):
        ids = [i for i in out.get("elements") or [] if isinstance(i, str)]
        for el in found:
            if el["id"] not in ids:
                ids.append(el["id"])
            used.append(_used(el, "elements"))
        out["elements"] = ids
        if len(ids) > 3:
            warnings.append("Kling 3.0 takes up to 3 elements per request")
    else:
        slot = image_field(schema)
        cinema = model_id.startswith("higgsfield/cinema-studio")
        if slot is None:
            warnings.append(
                f"{model_id} takes no reference images: only each element's description goes in the prompt"
            )
        current = [u for u in (out.get(slot[0]) or []) if isinstance(u, str)] if slot else []
        for el in found:
            label = el["name"].replace("_", " ")
            first: int | None = None
            if slot:
                key, limit = slot
                for url in el["image_urls"]:
                    if url in current:
                        first = first or current.index(url) + 1
                        continue
                    if limit is not None and len(current) >= limit:
                        warnings.append(
                            f"{key} is full ({limit} images): @{el['name']} did not get all its images"
                        )
                        break
                    current.append(url)
                    first = first or len(current)
            if cinema and first:
                replacement[el["name"]] = f"{label} <<<image_{first}>>>"
            else:
                replacement[el["name"]] = f"{label} ({el['description']})"
            used.append(_used(el, slot[0] if slot else None))
        if slot and current:
            out[slot[0]] = current
        out["prompt"] = MENTION_RE.sub(lambda m: replacement.get(m.group(1).lower(), m.group(0)), prompt)
    return out, used, warnings


def _used(el: dict, field: str | None) -> dict:
    return {"id": el["id"], "mention": f"@{el['name']}", "category": el.get("category"), "field": field,
            "image_urls": list(el["image_urls"])}  # fmt: skip
