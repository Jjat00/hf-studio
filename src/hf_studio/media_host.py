"""Dónde se alojan los archivos de entrada (imagen inicial, referencias, elementos, salidas reutilizadas).

Los modelos leen sus entradas desde una URL pública, así que HF Studio sube cada archivo local a un proveedor
que lo aloje gratis y pasa esa URL. Sirve cualquier proveedor con clave que sepa alojarlo (`Provider.upload`):
Higgsfield (≈7 días), APIMart (3 días, gratis dentro de su cupo) o KIE (24 horas), en ese orden. Si uno falla
se prueba el siguiente. Ninguno es obligatorio: basta con la clave de uno.

Cada URL sabe cuánto tiempo se puede reutilizar (`HostedUrl.reuse_for`, algo menos de lo que dura en su
proveedor): quien la guarda anota hasta cuándo vale y la vuelve a subir pasado ese momento.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Self

from .providers.base import Provider, ProviderError
from .service import ServiceError

log = logging.getLogger(__name__)

NO_HOST = (
    "Uploading files needs a key from a provider that hosts them: Higgsfield (HF_API_KEY), APIMart"
    " (APIMART_API_KEY), KIE (KIE_API_KEY), fal.ai (FAL_KEY) or ImagineArt (IMAGINE_API_KEY)."
    " Add one to .env and restart HF Studio."
)


class HostedUrl(str):
    """URL pública de un archivo subido, con el tiempo que se puede reutilizar antes de volver a subirlo."""

    reuse_for: timedelta

    def __new__(cls, url: str, reuse_for: timedelta) -> Self:
        hosted = super().__new__(cls, url)
        hosted.reuse_for = reuse_for
        return hosted

    def __reduce__(self) -> tuple:
        # Una copia (copy, deepcopy, pickle) es la URL a secas: lo que se guarda en JSON es solo el texto.
        return (str, (str(self),))


class MediaHost:
    """Sube un archivo al primer proveedor con clave que lo acepte (tipo y tamaño); si falla, al siguiente."""

    def __init__(self, providers: dict[str, Provider]):
        self.providers = providers

    def hosts(self, content_type: str, size: int) -> list[Provider]:
        return [p for p in self.providers.values() if p.can_host(content_type, size)]

    @property
    def configured(self) -> bool:
        return any(p.configured and p.upload_limits for p in self.providers.values())

    async def upload(self, data: bytes, content_type: str) -> HostedUrl:
        content_type = content_type.split(";")[0].strip().lower()
        hosts = self.hosts(content_type, len(data))
        if not hosts:
            if not self.configured:
                raise ServiceError(503, "no_media_host", NO_HOST)
            raise ServiceError(
                413,
                "no_media_host",
                f"No configured provider can host this {content_type} file of {len(data) // (1024 * 1024)} MB."
                " A Higgsfield key accepts larger files.",
            )
        last: ProviderError | None = None
        for provider in hosts:
            try:
                return HostedUrl(await provider.upload(data, content_type), provider.upload_reuse)
            except ProviderError as exc:
                last = exc
                log.warning("Subida a %s fallida (%s): %s", provider.name, exc.kind, exc.message)
        assert last is not None
        raise last
