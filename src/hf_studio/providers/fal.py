"""Proveedor fal.ai (https://fal.ai/docs).

Cola de inferencia (revisada el 2026-12-04, https://fal.ai/docs/api-reference/inference-api):
- `POST https://queue.fal.run/{endpoint}` con la entrada del modelo tal cual; responde `request_id`,
  `status_url`, `response_url` y `cancel_url`. `?fal_webhook=` avisa al terminar.
- `GET status_url` → `IN_QUEUE`, `IN_PROGRESS` o `COMPLETED`; un fallo también termina en `COMPLETED`, con
  `error` y `error_type`. El resultado se lee aparte con `GET response_url`: 200 con la salida del modelo, 422
  si el modelo rechazó la entrada, 499 si se canceló, 500/504 si falló el modelo o la plataforma.
- `PUT cancel_url` cancela.
Autenticación `Authorization: Key <FAL_KEY>`. fal cobra solo las salidas correctas, de un saldo prepagado.

API de plataforma (`https://api.fal.ai/v1`): `GET /models/pricing?endpoint_id=` da el precio unitario de cada
endpoint con cualquier clave; `GET /account/billing?expand=credits` da el saldo si la clave tiene el permiso
`billing:usage:read` (las claves «API» no lo tienen: entonces el saldo queda desconocido).

Subida de archivos (la del cliente oficial, fal-js `storage.ts`): `POST https://rest.fal.ai/storage/upload/
initiate?storage_type=fal-cdn-v3` con `{content_type, file_name}` devuelve `upload_url` y `file_url`; los bytes
van con `PUT upload_url`. La cabecera `X-Fal-Object-Lifecycle` fija cuánto dura el archivo.
"""

from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
import re
import uuid
from datetime import timedelta
from typing import Any

import httpx

from ..config import Settings
from .base import UPLOAD_CONTENT_TYPES, KeyCheck, Polled, Provider, ProviderError, Submitted, kind_for_status

# El navegador necesita el tipo correcto para mostrar la malla descargada.
mimetypes.add_type("model/gltf-binary", ".glb")
mimetypes.add_type("model/gltf+json", ".gltf")

API_URL = "https://api.fal.ai/v1"
REST_URL = "https://rest.fal.ai"
STATE = {"IN_QUEUE": "queued", "IN_PROGRESS": "in_progress"}
MODERATION = re.compile(r"nsfw|moderat|safety|content.?policy|violat|prohibit|inappropriate", re.IGNORECASE)
# Saldo agotado o cuenta bloqueada: fal responde 403 con un `detail` que lo dice.
NO_CREDITS = re.compile(r"balance|credit|spending|locked|billing|payment", re.IGNORECASE)
# Lo que dura un archivo subido en fal: lo fijamos (su valor por defecto no está documentado) y se reutiliza
# un poco menos.
UPLOAD_SECONDS = 7 * 24 * 3600
# Extensiones y tipos de los modelos 3D (GLB, FBX, OBJ…).
MODEL_TYPES = ("model/", "application/octet-stream")
MODEL_EXTENSIONS = (".glb", ".gltf", ".fbx", ".obj", ".usdz", ".stl", ".ply")


def _detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:300] or response.reason_phrase
    detail = body.get("detail") if isinstance(body, dict) else body
    if isinstance(detail, list):  # error de validación del modelo: [{loc, msg, type}]
        parts = []
        for item in detail:
            if isinstance(item, dict):
                where = ".".join(str(p) for p in item.get("loc") or [] if p != "body")
                parts.append(f"{where}: {item.get('msg')}" if where else str(item.get("msg")))
        return "; ".join(parts) or json.dumps(detail)[:300]
    return str(detail or body)[:300]


def _kind(status: int, message: str) -> str:
    if status == 403 and NO_CREDITS.search(message):
        return "credits"
    if MODERATION.search(message) and status in (400, 422):
        return "moderation"
    return kind_for_status(status)


def file_kind(url: str, content_type: str | None) -> str:
    path = url.split("?", 1)[0].lower()
    if path.endswith(MODEL_EXTENSIONS) or (content_type or "").startswith("model/"):
        return "3d"
    if (content_type or "").startswith(("image/", "video/", "audio/")):
        return (content_type or "").split("/", 1)[0]
    if path.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
        return "image"
    if path.endswith((".mp3", ".wav", ".m4a", ".aac", ".ogg")):
        return "audio"
    return "video"


def extract_outputs(result: Any) -> list[dict]:
    """Archivos de la salida de un modelo de fal (cada modelo tiene su esquema, pero los archivos siempre son
    `{url, content_type, …}`). De un modelo 3D se guarda una sola malla (la GLB si hay varias: `model_urls`
    repite la principal en otros formatos) y sus vistas previas."""
    files: list[dict] = []

    def walk(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            url = value.get("url")
            if isinstance(url, str) and url.startswith("http"):
                files.append({"key": key, "url": url, "content_type": value.get("content_type")})
                return
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, list):
            for v in value:
                walk(v, key)

    walk(result)
    outputs: list[dict] = []
    seen: set[str] = set()
    meshes = [f for f in files if file_kind(f["url"], f["content_type"]) == "3d"]
    mesh = next((f for f in meshes if f["url"].split("?", 1)[0].lower().endswith(".glb")), None) or next(
        iter(meshes), None
    )
    if mesh is not None:
        outputs.append({"kind": "3d", "url": mesh["url"], "content_type": mesh["content_type"]})
        seen.add(mesh["url"])
    for f in files:
        kind = file_kind(f["url"], f["content_type"])
        if f["url"] in seen or kind == "3d":
            continue
        seen.add(f["url"])
        out = {"kind": kind, "url": f["url"], "content_type": f["content_type"]}
        if mesh is not None and kind == "image":
            out["preview"] = True  # vista previa de la malla, no una imagen generada aparte
        outputs.append(out)
    return outputs


log = logging.getLogger(__name__)


# Endpoints que usamos y que entran y salen de /models/pricing (sin precio el 2026-12-31, con él el 2027-01-01): un 404
# en el lote lo tumba entero y buscar al culpable agota el límite de peticiones, así que cada uno se pide aparte.
UNSTABLE_PRICE = frozenset({"bytedance/seedance-2.6/text-to-video", "bytedance/seedance-2.6/image-to-video"})
PRICE_RETRIES = 4


class FalProvider(Provider):
    name = "fal"
    title = "fal.ai"
    env_var = "FAL_KEY"
    base_url = "https://queue.fal.run"
    signup_url = "https://fal.ai/login"
    key_url = "https://fal.ai/dashboard/keys"
    billing_url = "https://fal.ai/dashboard/billing"
    docs_url = "https://fal.ai/docs"
    blurb = (
        "3D models from an image or a text (Trellis, Hunyuan3D, Tripo) and models the other providers lack."
    )
    has_price_table = True
    upload_limits = dict.fromkeys(UPLOAD_CONTENT_TYPES, 1 << 40)  # el tope lo pone max_upload_bytes
    upload_reuse = timedelta(days=5)  # los subimos para 7 días

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        super().__init__(settings, transport)
        headers = {"Authorization": f"Key {self.key_from(settings)}"}
        timeout = httpx.Timeout(30.0, connect=10.0)
        self._queue = httpx.AsyncClient(
            base_url=self.base, headers=headers, timeout=timeout, transport=transport
        )
        self._api = httpx.AsyncClient(
            base_url=(settings.secret("FAL_API_URL") or API_URL).rstrip("/"),
            headers=headers,
            timeout=timeout,
            transport=transport,
        )
        self._rest = (settings.secret("FAL_REST_URL") or REST_URL).rstrip("/")

    async def aclose(self) -> None:
        await self._queue.aclose()
        await self._api.aclose()
        await super().aclose()

    def _error(self, response: httpx.Response) -> ProviderError:
        message = _detail(response)
        return ProviderError(
            _kind(response.status_code, message), message, response.status_code, provider=self.name
        )

    def _queue_url(self, url: str | None) -> str:
        """Solo se siguen URLs de la cola de fal (las de status y cancel vienen en sus respuestas)."""
        if not url or not (url.startswith((self.base + "/", "https://queue.fal"))):
            raise ProviderError("not_found", f"Unexpected fal queue URL: {url!r}", provider=self.name)
        return url

    async def check_key(self) -> KeyCheck:
        if not self.configured:
            return KeyCheck(False, message=f"Missing {self.env_var}")
        try:
            response = await self._api.get("/models/pricing", params={"endpoint_id": "fal-ai/trellis-2"})
        except httpx.TransportError as exc:
            return KeyCheck(None, message=f"Could not reach fal.ai ({type(exc).__name__})")
        if response.status_code in (401, 403):
            return KeyCheck(False, message=_detail(response))
        if not response.is_success:
            return KeyCheck(None, message=f"fal.ai answered HTTP {response.status_code}")
        return KeyCheck(True, await self._balance())

    async def _balance(self) -> float | None:
        """Saldo en USD, o None si la clave no tiene permiso de facturación (las de tipo «API»)."""
        try:
            response = await self._api.get("/account/billing", params={"expand": "credits"})
            credits = response.json().get("credits") if response.is_success else None
        except (httpx.TransportError, ValueError, AttributeError):
            return None
        if not isinstance(credits, dict) or str(credits.get("currency", "USD")).upper() != "USD":
            return None
        balance = credits.get("current_balance")
        return round(float(balance), 4) if isinstance(balance, int | float) else None

    async def upload(self, data: bytes, content_type: str) -> str:
        sent = "audio/wav" if content_type == "audio/x-wav" else content_type
        name = f"{uuid.uuid4().hex}{mimetypes.guess_extension(sent) or ''}"
        try:
            response = await self._plain.post(
                f"{self._rest}/storage/upload/initiate",
                params={"storage_type": "fal-cdn-v3"},
                json={"content_type": sent, "file_name": name},
                headers={
                    "Authorization": f"Key {self.key_from(self.settings)}",
                    "X-Fal-Object-Lifecycle": json.dumps({"expiration_duration_seconds": UPLOAD_SECONDS}),
                },
            )
            if not response.is_success:
                raise self._error(response)
            target = response.json()
            upload_url, file_url = target.get("upload_url"), target.get("file_url")
            if not (
                isinstance(upload_url, str) and isinstance(file_url, str) and file_url.startswith("https://")
            ):
                raise ProviderError(
                    "server", f"fal upload without a URL: {str(target)[:200]}", provider=self.name
                )
            put = await self._plain.put(upload_url, content=data, headers={"Content-Type": sent})
        except httpx.TransportError as exc:
            raise ProviderError(
                "network", f"Network error while uploading: {exc}", provider=self.name
            ) from exc
        except ValueError as exc:
            raise ProviderError(
                "server", "fal upload answered something that is not JSON", provider=self.name
            ) from exc
        if not put.is_success:
            raise ProviderError(kind_for_status(put.status_code), f"fal upload failed: HTTP {put.status_code}",
                                put.status_code, provider=self.name)  # fmt: skip
        return file_url

    async def submit_job(
        self, model: str, arguments: dict[str, Any], webhook_url: str | None = None
    ) -> Submitted:
        params = {"fal_webhook": webhook_url} if webhook_url else None
        try:
            response = await self._queue.post(f"/{model}", json=arguments, params=params)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderError("network", f"Could not connect to fal.ai: {exc}", provider=self.name) from exc
        except httpx.TransportError as exc:
            raise ProviderError(
                "ambiguous", f"Submission got no response ({type(exc).__name__})", provider=self.name
            ) from exc
        if response.status_code >= 500:
            # Un 5xx al encolar no dice si la petición quedó en la cola.
            raise ProviderError("ambiguous", f"fal.ai answered HTTP {response.status_code}", response.status_code,
                                provider=self.name)  # fmt: skip
        if not response.is_success:
            raise self._error(response)
        try:
            data = response.json()
        except ValueError:
            data = {}
        request_id = data.get("request_id") if isinstance(data, dict) else None
        if not request_id:
            raise ProviderError(
                "ambiguous", "fal.ai queued the request without a request_id", provider=self.name
            )
        status_url = data.get("status_url") or f"{self.base}/{model}/requests/{request_id}/status"
        cancel_url = data.get("cancel_url") or f"{self.base}/{model}/requests/{request_id}/cancel"
        return Submitted(request_id, "queued", status_url=status_url, cancel_url=cancel_url, raw=data)

    async def poll_job(self, request_id: str, status_url: str | None = None) -> Polled:
        url = self._queue_url(status_url)
        try:
            response = await self._queue.get(url)
        except httpx.TransportError as exc:
            raise ProviderError(
                "network", f"Network error while checking status: {exc}", provider=self.name
            ) from exc
        if not response.is_success:
            raise self._error(response)
        data = response.json()
        status = str(data.get("status", "")).upper()
        if status != "COMPLETED":
            return Polled(STATE.get(status, "in_progress"), raw=data)
        if data.get("error"):
            return self._failed(str(data["error"]), data)
        result_url = data.get("response_url") or url.removesuffix("/status")
        try:
            result = await self._queue.get(self._queue_url(result_url))
        except httpx.TransportError as exc:
            raise ProviderError(
                "network", f"Network error while reading the result: {exc}", provider=self.name
            ) from exc
        if result.status_code == 499:
            return Polled("canceled", error="Canceled", raw=data)
        if result.status_code in (401, 403, 404, 429):
            raise self._error(result)  # el resultado sigue ahí: se vuelve a intentar
        if not result.is_success:
            return self._failed(_detail(result), data)
        try:
            body = result.json()
        except ValueError:
            return self._failed("fal.ai returned a result that is not JSON", data)
        outputs = extract_outputs(body)
        if not outputs:
            return self._failed(f"fal.ai returned no files: {json.dumps(body)[:200]}", data)
        return Polled("completed", outputs, raw={"status": data, "result": body})

    @staticmethod
    def _failed(message: str, raw: dict) -> Polled:
        return Polled("nsfw" if MODERATION.search(message) else "failed", error=message, raw=raw)

    async def cancel_job(self, request_id: str, cancel_url: str | None = None) -> None:
        try:
            response = await self._queue.put(self._queue_url(cancel_url))
        except httpx.TransportError as exc:
            raise ProviderError(
                "network", f"Could not reach fal.ai to cancel: {exc}", provider=self.name
            ) from exc
        if response.status_code == 400:
            raise ProviderError("too_late", "The request already finished", 400, provider=self.name)
        if not response.is_success:
            raise self._error(response)

    @classmethod
    def routes(cls):
        from ..store import routes as store_routes

        return store_routes(cls.name)

    async def fetch_prices(self) -> dict[str, float]:
        """Precio unitario de cada endpoint que usamos, `{endpoint_id: usd}` (pide clave; de 50 en 50). Los
        recargos (resolución, texturas…) los aplica la ruta de cada modelo sobre ese precio base."""
        if not self.configured:
            return {}
        endpoints = sorted({r.model for found in self.routes().values()
                            for r in (found if isinstance(found, tuple) else (found,))})  # fmt: skip
        stable = [e for e in endpoints if e not in UNSTABLE_PRICE]
        prices: dict[str, float] = {}
        pending = [stable[i : i + 50] for i in range(0, len(stable), 50)]
        pending += [[e] for e in endpoints if e in UNSTABLE_PRICE]
        while pending:
            chunk = pending.pop(0)
            response = await self._get_prices(chunk)
            if response.status_code == 404:
                # fal responde 404 a todo el lote si uno solo de sus endpoints no tiene precio: se parte por la mitad
                # hasta dar con él (de uno en uno se agota su límite de peticiones) y los demás siguen al día.
                if len(chunk) == 1:
                    log.warning("fal.ai has no price for %s", chunk[0])
                else:
                    half = len(chunk) // 2
                    pending[:0] = [chunk[:half], chunk[half:]]
                continue
            response.raise_for_status()
            prices.update(_usd_prices(response.json()))
        return prices

    async def _get_prices(self, endpoints: list[str]) -> httpx.Response:
        """Una consulta de precios; si fal pide esperar (429), espera lo que diga `Retry-After` y repite."""
        for _ in range(PRICE_RETRIES):
            response = await self._api.get("/models/pricing", params={"endpoint_id": ",".join(endpoints)})
            if response.status_code != 429:
                break
            wait = response.headers.get("retry-after", "")
            await asyncio.sleep(min(int(wait) if wait.isdigit() else 30, 60) + 1)
        return response


def _usd_prices(data: dict) -> dict[str, float]:
    """`{endpoint_id: precio unitario}` de una respuesta de /models/pricing (solo los que van en USD)."""
    return {
        row["endpoint_id"]: float(row["unit_price"])
        for row in data.get("prices") or []
        if str(row.get("currency", "USD")).upper() == "USD" and isinstance(row.get("unit_price"), int | float)
    }
