"""Proveedor ImagineArt (https://platform.imagine.art/docs).

API asíncrona (revisada el 2026-12-18 contra la documentación y el catálogo público
`GET /v1/models`): `POST /v1/image/generate` o `POST /v1/video/generate` con
`{model, input}` responde 202 con `data.id` y `data.status` en `pending`; el estado se
consulta en `GET /v1/generations/{id}/status` (`pending`, `processing`, `completed` o
`failed`, con las salidas en `data.images` / `data.videos`). Autenticación
`Authorization: Bearer <IMAGINE_API_KEY>`. `GET /v1/models` y `GET /v1/cost` son públicos:
los precios llegan en créditos (1 crédito = 0,003 USD) y se convierten aquí a USD.

Los archivos de entrada se alojan con su API de assets: crear la subida
(`POST /v1/assets/files/uploads`), enviar los bytes a la URL firmada y esperar a que el
estado sea `finished`; la URL pública es `https://asset.imagine.art/processed/{id}`.
"""

from __future__ import annotations

import asyncio
import re
from datetime import timedelta
from typing import Any

import httpx

from ..config import Settings
from .base import (
    UPLOAD_CONTENT_TYPES,
    KeyCheck,
    Polled,
    Provider,
    ProviderError,
    Submitted,
    kind_for_status,
    media_kind,
)

# Modelos propios de ImagineArt que declara `store/imagineart.py`, por endpoint de envío.
IMAGE_MODELS = frozenset(
    {
        "imagineart-2.0",
        "imagineart-2.0-edit",
        "imagineart-1.5",
        "imagineart-1.5-pro",
        "z-image-turbo",
        "imagineart-image-enhance",
    }
)
VIDEO_MODELS = frozenset({"imagineart-frame-1.0", "imagineart-video-upscale"})
CREDIT_USD = 0.003
STATE = {"pending": "queued", "processing": "in_progress", "completed": "completed", "failed": "failed"}
MODERATION = re.compile(r"nsfw|moderat|safety|content.?policy|violat|prohibit|inappropriate", re.IGNORECASE)
# Factores de `/cost` que multiplican el precio base por un valor elegido (el resto, como la
# duración del audio o del video de entrada, lo aplica la ruta con las pistas de medición).
PRICED_FACTORS = ("resolution", "scale")


def _message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:300] or response.reason_phrase
    if isinstance(body, dict):
        return str(body.get("message") or body.get("error") or body)[:300]
    return str(body)[:300]


def _kind(status: int, message: str) -> str:
    if status in (422, 451) or (status == 400 and MODERATION.search(message)):
        return "moderation"
    if status == 410:  # modelo desactivado: otro proveedor puede hacer el pedido
        return "unsupported"
    return kind_for_status(status)


def _outputs(data: dict) -> list[dict]:
    outputs = []
    for key, default in (("images", "image"), ("videos", "video")):
        for item in data.get(key) or []:
            url = item.get("url") if isinstance(item, dict) else item
            if isinstance(url, str) and url.startswith("http"):
                outputs.append({"kind": media_kind(url, default), "url": url, "content_type": None})
    return outputs


def _polled(data: dict) -> Polled:
    status = STATE.get(str(data.get("status", "")).lower(), "in_progress")
    if status == "completed":
        outputs = _outputs(data)
        if outputs:
            return Polled("completed", outputs, raw=data)
        return Polled("failed", error="ImagineArt returned no files", raw=data)
    if status == "failed":
        error = str(data.get("error") or data.get("message") or "ImagineArt generation failed")
        return Polled("nsfw" if MODERATION.search(error) else "failed", error=error, raw=data)
    return Polled(status, raw=data)


class ImagineArtProvider(Provider):
    name = "imagineart"
    title = "ImagineArt"
    env_var = "IMAGINE_API_KEY"
    base_url = "https://api.imagine.art/v1"
    signup_url = "https://platform.imagine.art"
    key_url = "https://platform.imagine.art"
    billing_url = "https://platform.imagine.art"
    docs_url = "https://platform.imagine.art/docs"
    blurb = "ImagineArt 2.0 and 1.5 image models, Z-Image Turbo, image enhance and Frame 1.0 talking video."
    has_price_table = True
    upload_limits = dict.fromkeys(UPLOAD_CONTENT_TYPES, 100 * 1024 * 1024)
    upload_reuse = timedelta(days=1)

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        super().__init__(settings, transport)
        key = self.key_from(settings)
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        self._api = httpx.AsyncClient(
            base_url=self.base, headers=headers, timeout=httpx.Timeout(30.0, connect=10.0),
            transport=transport,
        )  # fmt: skip

    async def aclose(self) -> None:
        await self._api.aclose()
        await super().aclose()

    def _require_key(self) -> None:
        if not self.configured:
            raise ProviderError("auth", f"Missing {self.env_var}", provider=self.name)

    def _error(self, response: httpx.Response) -> ProviderError:
        message = _message(response)
        return ProviderError(
            _kind(response.status_code, message), message, response.status_code, provider=self.name
        )

    async def check_key(self) -> KeyCheck:
        if not self.configured:
            return KeyCheck(False, message=f"Missing {self.env_var}")
        try:
            response = await self._api.get("/usage/balance")
        except httpx.TransportError as exc:
            return KeyCheck(None, message=f"Could not reach ImagineArt ({type(exc).__name__})")
        if response.status_code in (401, 403):
            return KeyCheck(False, message=_message(response))
        if not response.is_success:
            return KeyCheck(None, message=f"ImagineArt answered HTTP {response.status_code}")
        balance = None
        try:
            data = response.json().get("data") or {}
        except (ValueError, AttributeError):
            data = {}
        if isinstance(data, dict):
            for field in ("credits", "remaining_credits", "balance_credits", "balance"):
                value = data.get(field)
                if isinstance(value, int | float):
                    balance = round(float(value) * CREDIT_USD, 4)
                    break
        return KeyCheck(True, balance)

    async def submit_job(
        self, model: str, arguments: dict[str, Any], webhook_url: str | None = None
    ) -> Submitted:
        # ImagineArt no documenta webhooks de generación: el worker sondea, como con el resto.
        self._require_key()
        if model in IMAGE_MODELS:
            path = "/image/generate"
        elif model in VIDEO_MODELS:
            path = "/video/generate"
        else:
            raise ProviderError("unsupported", f"ImagineArt does not offer {model}", provider=self.name)
        try:
            response = await self._api.post(path, json={"model": model, "input": arguments})
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderError("network", f"Could not connect to ImagineArt: {exc}",
                                provider=self.name) from exc  # fmt: skip
        except httpx.TransportError as exc:
            raise ProviderError("ambiguous", f"Submission got no response ({type(exc).__name__})",
                                provider=self.name) from exc  # fmt: skip
        if response.status_code >= 500:
            # Un 5xx al enviar no dice si la generación quedó creada (y cobrada).
            raise ProviderError("ambiguous", f"ImagineArt answered HTTP {response.status_code}",
                                response.status_code, provider=self.name)  # fmt: skip
        if not response.is_success:
            raise self._error(response)
        try:
            data = response.json().get("data") or {}
        except (ValueError, AttributeError):
            data = {}
        request_id = data.get("id") if isinstance(data, dict) else None
        if not request_id:
            raise ProviderError("ambiguous", "ImagineArt accepted the request without an id",
                                provider=self.name)  # fmt: skip
        polled = _polled(data)
        return Submitted(
            str(request_id), polled.status, raw=data,
            polled=polled if polled.status in ("completed", "failed", "nsfw") else None,
        )  # fmt: skip

    async def poll_job(self, request_id: str, status_url: str | None = None) -> Polled:
        self._require_key()
        try:
            response = await self._api.get(f"/generations/{request_id}/status")
        except httpx.TransportError as exc:
            raise ProviderError("network", f"Network error while checking status: {exc}",
                                provider=self.name) from exc  # fmt: skip
        if not response.is_success:
            raise self._error(response)
        try:
            data = response.json().get("data") or {}
        except (ValueError, AttributeError) as exc:
            raise ProviderError("server", "ImagineArt status is not JSON", provider=self.name) from exc
        return _polled(data if isinstance(data, dict) else {})

    async def upload(self, data: bytes, content_type: str) -> str:
        self._require_key()
        try:
            created = await self._api.post(
                "/assets/files/uploads",
                json={"content_type": content_type, "content_length": len(data)},
            )
            if not created.is_success:
                raise self._error(created)
            upload = created.json().get("data") or {}
            upload_id, upload_url = upload.get("id"), upload.get("upload_url")
            if not (isinstance(upload_id, str) and isinstance(upload_url, str)):
                raise ProviderError("server", "ImagineArt upload without an id or URL",
                                    provider=self.name)  # fmt: skip
            # La URL firmada no lleva la clave: va por el cliente sin credenciales.
            put = await self._plain.put(upload_url, content=data, headers={"Content-Type": content_type})
            if not put.is_success:
                raise ProviderError(kind_for_status(put.status_code),
                                    f"ImagineArt upload failed: HTTP {put.status_code}",
                                    put.status_code, provider=self.name)  # fmt: skip
            for _ in range(30):
                status = await self._api.get(f"/assets/files/{upload_id}/status")
                if status.status_code == 500:
                    await asyncio.sleep(2)  # procesando: la documentación pide seguir sondeando
                    continue
                if not status.is_success:
                    raise self._error(status)
                state = (status.json().get("data") or {}).get("status")
                if state == "finished":
                    return f"https://asset.imagine.art/processed/{upload_id}"
                if state == "error":
                    raise ProviderError("server", "ImagineArt could not process the uploaded file",
                                        provider=self.name)  # fmt: skip
                await asyncio.sleep(2)
        except httpx.TransportError as exc:
            raise ProviderError("network", f"Network error while uploading: {exc}",
                                provider=self.name) from exc  # fmt: skip
        except ValueError as exc:
            raise ProviderError("server", "ImagineArt upload answered something that is not JSON",
                                provider=self.name) from exc  # fmt: skip
        raise ProviderError("unavailable", "ImagineArt upload is still processing", provider=self.name)

    @classmethod
    def routes(cls):
        from ..store import routes as store_routes

        return store_routes(cls.name)

    async def fetch_prices(self) -> dict[str, float]:
        """Precios públicos de `GET /cost` en USD: `{modelo: usd}` y `{modelo|valor: usd}` cuando un
        factor elegido (resolución, escala) multiplica la base. En video es el precio por segundo."""
        response = await self._api.get("/cost")
        response.raise_for_status()
        tables = response.json().get("data") or {}
        prices: dict[str, float] = {}
        for table in tables.values():
            if not isinstance(table, dict):
                continue
            for model, row in table.items():
                if model not in IMAGE_MODELS | VIDEO_MODELS or not isinstance(row, dict):
                    continue
                base = row.get("base")
                if not isinstance(base, int | float):
                    continue
                factors = row.get("factors") or {}
                priced = [
                    factors[name]["values"]
                    for name in PRICED_FACTORS
                    if isinstance(factors.get(name), dict) and isinstance(factors[name].get("values"), dict)
                ]
                if not priced:
                    prices[model] = round(float(base) * CREDIT_USD, 6)
                    continue
                for value, multiplier in priced[0].items():
                    if isinstance(multiplier, int | float):
                        prices[f"{model}|{value}"] = round(float(base) * float(multiplier) * CREDIT_USD, 6)
        return prices
