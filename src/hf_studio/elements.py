"""Elementos de HF Studio: personajes, lugares o props reutilizables (como los de Cinema Studio).

La API pública de Higgsfield no permite crear ni leer sus elementos (solo acepta ids decimales de la cuenta),
así que HF Studio guarda los suyos: nombre, categoría, descripción y de 1 a 4 imágenes JPG o PNG. En cualquier
modelo con referencias de imagen, la UI añade sus imágenes (con URLs vigentes, `fresh_urls`) a esas referencias. En una generación se
pasan por su id (`el_…`) en el campo `elements` del modelo y se citan en el prompt con `@nombre`. Solo APIMart
(`element_list`) y KIE (`kling_elements`) los aceptan, con las imágenes en línea; Higgsfield queda fuera.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
import secrets
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import ACTIVE, Element, Job, utcnow
from .media import matches_type

PREFIX = "el_"
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")
MIN_IMAGES, MAX_IMAGES = 1, 4
KLING_MIN_IMAGES = 2  # Kling 3.0 pide 2 a 4 imágenes por elemento
CATEGORIES = ("character", "location", "prop", "other")
MAX_PER_REQUEST = 3  # APIMart y KIE admiten hasta 3 elementos por tarea
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # límite de KIE por imagen
CONTENT_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}  # KIE solo acepta JPG y PNG
# Las URLs de CloudFront de Higgsfield duran unos 7 días: se vuelven a subir pasados 5.
REFRESH_AFTER = timedelta(days=5)
# Un borrado se purga (fila e imágenes) solo pasado este margen: una creación de trabajo que comprobó el
# elemento vivo justo antes de insertarse siempre termina antes (revisión 44).
PURGE_GRACE = timedelta(minutes=10)


class ElementError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def is_element_id(value: Any) -> bool:
    return isinstance(value, str) and value.startswith(PREFIX)


def new_element_id() -> str:
    return PREFIX + secrets.token_hex(6)


def check_name(name: str) -> str:
    name = (name or "").strip().lower()
    if not NAME_RE.match(name):
        raise ElementError(
            422, "invalid_name",
            "The name must be 2 to 32 characters: lowercase letters, digits or _, starting with a letter "
            "(it is cited in the prompt as @name)",
        )  # fmt: skip
    return name


def check_image(data: bytes, content_type: str) -> str:
    """Tipo real de una imagen de elemento (por su firma, no por lo que diga el cliente)."""
    for kind in CONTENT_TYPES:
        if matches_type(data[:16], kind):
            if len(data) > MAX_IMAGE_BYTES:
                raise ElementError(413, "too_large", "Each element image must be at most 10 MB")
            return kind
    raise ElementError(415, "unsupported_media", "Element images must be JPG or PNG")


def folder(storage: Path, element_id: str) -> Path:
    return Path(storage) / "elements" / element_id


def element_out(element: Element) -> dict:
    return {
        "id": element.id,
        "name": element.name,
        "description": element.description,
        "mention": f"@{element.name}",
        "category": element.category or "other",
        "images": [f"/v1/elements/{element.id}/images/{i}" for i in range(len(element.images))],
        "sources": list(element.sources or []),
        "created_at": element.created_at.isoformat() + "Z",
    }


def hosted_image(file: str, content_type: str, url: str) -> dict:
    """Entrada de `Element.images` para una imagen recién subida; `url` puede traer `reuse_for`
    (media_host.HostedUrl) y entonces se anota hasta cuándo vale."""
    image = {"file": file, "content_type": content_type, "url": str(url)}
    reuse_for = getattr(url, "reuse_for", None)
    if reuse_for is not None:
        image["fresh_until"] = (utcnow() + reuse_for).isoformat()
    return image


def _fresh(element: Element) -> bool:
    if not all(i.get("url") for i in element.images):
        return False
    now = utcnow()
    for image in element.images:
        until = image.get("fresh_until")
        # Sin `fresh_until`: imágenes subidas antes de media_host.py, todas en Higgsfield (~7 días).
        if (datetime.fromisoformat(until) if until else element.uploaded_at + REFRESH_AFTER) <= now:
            return False
    return True


async def fresh_urls(element: Element, storage: Path, upload) -> list[str]:
    """URLs públicas de las imágenes; si alguna dejó de estar vigente en el proveedor que la aloja, las vuelve
    a subir desde la copia local (subir no cobra). `upload(data, content_type) -> url`."""
    if _fresh(element):
        return [i["url"] for i in element.images]
    images = []
    for image in element.images:
        data = (folder(storage, element.id) / image["file"]).read_bytes()
        images.append({**image, **hosted_image(image["file"], image["content_type"],
                                               await upload(data, image["content_type"]))})  # fmt: skip
    element.images, element.uploaded_at = images, utcnow()
    return [i["url"] for i in images]


def element_ids(values: Any) -> list[str]:
    return [v for v in values if is_element_id(v)] if isinstance(values, list) else []


async def check_available(session: AsyncSession, values: Any) -> None:
    """Una petición nueva solo puede citar elementos que existen y no están borrados (404 si no)."""
    ids = element_ids(values)
    if not ids:
        return
    live = set(
        await session.scalars(select(Element.id).where(Element.id.in_(ids), Element.deleted_at.is_(None)))
    )
    missing = [i for i in ids if i not in live]
    if missing:
        raise ElementError(404, "element_not_found", f"Unknown element(s): {', '.join(missing)}")


async def purge_deleted(session: AsyncSession, storage: Path) -> None:
    """Borra del todo los elementos borrados hace más de `PURGE_GRACE` que ya no cita ningún trabajo activo
    (fila e imágenes). Junto con `check_available` justo antes de insertar un trabajo, un trabajo nunca queda
    apuntando a un elemento purgado."""
    cutoff = utcnow() - PURGE_GRACE
    deleted = list(await session.scalars(select(Element).where(Element.deleted_at < cutoff)))
    if not deleted:
        return
    in_use = {v for values in await session.scalars(select(Job.input).where(Job.status.in_(ACTIVE)))
              for v in element_ids((values or {}).get("elements"))}  # fmt: skip
    gone = [e for e in deleted if e.id not in in_use]
    for element in gone:
        await session.delete(element)
    await session.commit()
    for element in gone:
        shutil.rmtree(folder(storage, element.id), ignore_errors=True)


async def resolve(session: AsyncSession, values: list, storage: Path, upload) -> dict[str, dict]:
    """`{id: {name, description, image_urls}}` de los elementos de HF Studio citados en `values` (los ids
    decimales de Higgsfield se ignoran), con URLs vigentes. Incluye los borrados que siguen guardados: un
    trabajo ya creado los necesita; las peticiones nuevas pasan antes por `check_available`. Un id que ya no
    existe es un error: nunca se envía un elemento vacío."""
    ids = element_ids(values)
    if not ids:
        return {}
    found = {e.id: e for e in await session.scalars(select(Element).where(Element.id.in_(ids)))}
    missing = [i for i in ids if i not in found]
    if missing:
        raise ElementError(404, "element_not_found", f"Unknown element(s): {', '.join(missing)}")
    resolved = {}
    for element_id in ids:
        element = found[element_id]
        if len(element.images) < KLING_MIN_IMAGES:
            raise ElementError(
                422,
                "element_too_few_images",
                f"@{element.name} needs at least 2 images to use it in Kling 3.0",
            )
        resolved[element_id] = {
            "name": element.name,
            "description": element.description,
            "image_urls": await fresh_urls(element, storage, upload),
        }
    await session.commit()  # guarda las URLs renovadas
    return resolved


IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _output_hashes(storage: Path, files: dict[str, list[dict]]) -> dict[str, dict]:
    """`{sha256: {generation_id, output_index}}` de las imágenes guardadas de cada generación y de los fotogramas
    ya extraídos de sus videos (`<video>.first.png` y `.last.png`, los que usa «Nombrar»)."""
    found: dict[str, dict] = {}
    for job_id, entries in files.items():
        base = storage / "outputs" / job_id
        for entry in entries:
            path = base / entry["name"]
            candidates = [path] if path.suffix.lower() in IMAGE_SUFFIXES else []
            if entry.get("kind") == "video":
                candidates += [path.with_name(f"{path.stem}.{end}") for end in ("first.png", "last.png")]
            for file in candidates:
                if file.is_file():
                    found.setdefault(_digest(file), {"generation_id": job_id, "output_index": entry["index"]})
    return found


async def backfill_sources(session: AsyncSession, storage: Path) -> None:
    """Elementos nombrados antes de guardar `sources`: busca su generación por el contenido de sus imágenes (son
    copias exactas de la salida o del fotograma). Lo que no aparece queda en `[]` y no se vuelve a buscar."""
    pending = list(await session.scalars(select(Element).where(Element.sources.is_(None))))
    if not pending:
        return
    rows = await session.execute(select(Job.id, Job.files).where(Job.status == "completed"))
    files = {job_id: list(entries or []) for job_id, entries in rows}
    hashes = await asyncio.to_thread(_output_hashes, storage, files)
    for element in pending:
        sources = []
        for image in element.images:
            file = folder(storage, element.id) / image["file"]
            hit = hashes.get(_digest(file)) if file.is_file() else None
            if hit and hit not in sources:
                sources.append(hit)
        element.sources = sources
    await session.commit()
