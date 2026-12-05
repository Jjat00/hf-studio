"""Comprobaciones de medios contra SSRF (revisión 28 de Codex).

Un archivo «propio» no hace confiable su contenido: un manifiesto DASH/HLS subido como `video/mp4` hace que
ffprobe abra las URLs que trae dentro. Por eso las subidas se validan por su firma real y la duración se
mide sobre una copia local, sin red y solo con demuxers de contenedores de video.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

import httpx

from .audio import PROBE_GUARD, _run

# Firma (magic bytes) de cada tipo de subida admitido.
_SIGNATURES = {
    "image/png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/jpeg": lambda b: b.startswith(b"\xff\xd8\xff"),
    "image/jpg": lambda b: b.startswith(b"\xff\xd8\xff"),
    "image/gif": lambda b: b.startswith((b"GIF87a", b"GIF89a")),
    "image/webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
    "audio/wav": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WAVE",
    "audio/x-wav": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WAVE",
    "video/mp4": lambda b: b[4:8] == b"ftyp",
}
# Demuxers de contenedor: nada de dash, hls, concat, image2… que abren otros archivos o URLs.
VIDEO_FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm"


def _head(path: Path) -> bytes:
    """Los primeros bytes (firma) de un archivo local."""
    with path.open("rb") as fh:
        return fh.read(16)


def is_media_container(head: bytes) -> bool:
    """Firma de un contenedor de audio o video que ffmpeg puede leer sin abrir nada más."""
    return (
        head[4:8] == b"ftyp"  # MP4, MOV, M4A
        or head[:4] == b"\x1a\x45\xdf\xa3"  # Matroska, WebM
        or (head[:4] == b"RIFF" and head[8:12] == b"WAVE")
        or head[:3] == b"ID3"
        or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)  # MP3 / AAC ADTS
        or head[:4] in (b"OggS", b"fLaC")
    )


async def download(url: str, client: httpx.AsyncClient, max_bytes: int, dest: Path) -> bool:
    """Descarga controlada: solo HTTPS, sin seguir redirecciones, con tope de tamaño."""
    if not url.startswith("https://"):
        return False
    size = 0
    try:
        async with client.stream("GET", url, follow_redirects=False) as response:
            if response.status_code != 200:
                return False
            with dest.open("wb") as fh:
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > max_bytes:
                        return False
                    fh.write(chunk)
    except httpx.HTTPError:
        return False
    return size > 0


async def cached_source(url: str, storage: Path, client: httpx.AsyncClient, max_bytes: int) -> str | None:
    """Copia local de un medio remoto propio (una sola descarga por URL) para dárselo a ffmpeg. None si no se
    pudo descargar o no es un contenedor de audio o video. Las rutas locales se devuelven tal cual."""
    if "://" not in url:
        return url
    folder = Path(storage) / "sources"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / hashlib.sha256(url.encode()).hexdigest()
    if path.is_file():
        return str(path)
    # Un temporal propio por descarga: dos descargas simultáneas de la misma URL no se pisan (revisión 30).
    fd, name = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".part", dir=folder)
    os.close(fd)
    tmp = Path(name)
    try:
        if not await download(url, client, max_bytes, tmp):
            return None
        if not is_media_container(_head(tmp)):
            return None
        tmp.replace(path)  # atómico; si otra descarga ganó, el contenido es el mismo
    finally:
        tmp.unlink(missing_ok=True)
    return str(path)


def matches_type(data: bytes, content_type: str) -> bool:
    check = _SIGNATURES.get(content_type)
    return bool(check and check(data[:16]))


def image_size(data: bytes) -> tuple[int, int] | None:
    """Ancho y alto de un PNG, JPEG o WEBP leídos de su cabecera (sin decodificar la imagen)."""
    if data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8X" and len(data) >= 30:
            return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
        if chunk == b"VP8L" and len(data) >= 25:
            bits = int.from_bytes(data[21:25], "little")
            return 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
        if chunk == b"VP8 " and len(data) >= 30:
            return int.from_bytes(data[26:28], "little") & 0x3FFF, int.from_bytes(
                data[28:30], "little"
            ) & 0x3FFF
        return None
    if data.startswith(b"\xff\xd8"):
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                return None
            marker = data[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            length = int.from_bytes(data[i + 2 : i + 4], "big")
            # SOF0 a SOF15, menos DHT (C4), JPG (C8) y DAC (CC): ahí van el alto y el ancho.
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return int.from_bytes(data[i + 7 : i + 9], "big"), int.from_bytes(data[i + 5 : i + 7], "big")
            i += 2 + length
    return None


async def local_image_size(url: str, client: httpx.AsyncClient, max_bytes: int) -> tuple[int, int] | None:
    """Descarga `url` (HTTPS, sin redirecciones, con tope) y lee el tamaño de la imagen de su cabecera."""
    with tempfile.TemporaryDirectory(prefix="hfs-probe-") as tmp:
        path = Path(tmp) / "image"
        if not await download(url, client, max_bytes, path):
            return None
        return image_size(path.read_bytes())


async def local_video_probe(
    url: str, client: httpx.AsyncClient, max_bytes: int, ffprobe: str = "ffprobe"
) -> dict | None:
    """Duración, ancho, alto y fotogramas por segundo de un video (MP4, MOV, Matroska, WebM), medidos en local."""
    with tempfile.TemporaryDirectory(prefix="hfs-probe-") as tmp:
        path = Path(tmp) / "media"
        if not await download(url, client, max_bytes, path):
            return None
        head = _head(path)
        if not matches_type(head, "video/mp4") and head[:4] != b"\x1a\x45\xdf\xa3":
            return None
        code, out = await _run(
            ffprobe, "-v", "error", *PROBE_GUARD, "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate:format=duration", "-of", "json", str(path),
        )  # fmt: skip
    if code != 0:
        return None
    try:
        data = json.loads(out)
        seconds = float(data["format"]["duration"])
    except (ValueError, KeyError, TypeError):
        return None
    found: dict = {"seconds": seconds}
    stream = (data.get("streams") or [{}])[0]
    if isinstance(stream.get("width"), int) and isinstance(stream.get("height"), int):
        found["width"], found["height"] = stream["width"], stream["height"]
    try:
        num, _, den = str(stream.get("r_frame_rate", "")).partition("/")
        if float(den or 1) > 0 and float(num) > 0:
            found["fps"] = round(float(num) / float(den or 1), 3)
    except ValueError:
        pass
    return found


async def local_duration(
    url: str, client: httpx.AsyncClient, max_bytes: int, ffprobe: str = "ffprobe", audio: bool = False
) -> float | None:
    """Descarga `url` (HTTPS, sin seguir redirecciones, con tope de tamaño) y mide su duración en local.
    `audio`: también contenedores de solo audio (MP3, WAV, M4A, Ogg, FLAC)."""
    with tempfile.TemporaryDirectory(prefix="hfs-probe-") as tmp:
        path = Path(tmp) / "media"
        if not await download(url, client, max_bytes, path):
            return None
        head = _head(path)
        if audio:
            if not is_media_container(head):
                return None
        elif not matches_type(head, "video/mp4") and head[:4] != b"\x1a\x45\xdf\xa3":
            return None  # ni MP4/MOV ni Matroska/WebM
        code, out = await _run(
            ffprobe, "-v", "error", *PROBE_GUARD, "-show_entries", "format=duration", "-of", "csv=p=0", str(path),
        )  # fmt: skip
    try:
        return float(out) if code == 0 else None
    except ValueError:
        return None
