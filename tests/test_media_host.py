"""Alojamiento de archivos de entrada (media_host.py): cualquier proveedor con clave que sepa alojarlos sirve,
Higgsfield no es obligatorio. Servidores falsos con httpx.MockTransport: nada sale a la red."""

from __future__ import annotations

import copy
from datetime import timedelta

import httpx
import pytest

from hf_studio.config import Settings
from hf_studio.media_host import HostedUrl, MediaHost
from hf_studio.providers.registry import build
from hf_studio.service import ServiceError

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32


def providers(handler, hf: str = "", **keys):
    settings = Settings(
        _env_file=None, hf_api_key=hf, provider_keys={"APIMART_API_KEY": "", "KIE_API_KEY": "", **keys}
    )
    return build(settings, httpx.MockTransport(handler))


async def close(found) -> None:
    for p in found.values():
        await p.aclose()


async def test_without_any_hosting_key_the_upload_explains_which_keys_work():
    found = providers(lambda r: pytest.fail("no request expected"))
    try:
        with pytest.raises(ServiceError) as err:
            await MediaHost(found).upload(PNG, "image/png")
        assert err.value.status == 503 and "KIE_API_KEY" in err.value.message
    finally:
        await close(found)


async def test_kie_alone_hosts_the_file_for_a_day():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"success": True, "code": 200, "msg": "ok",
                                         "data": {"downloadUrl": "https://tempfile.redpandaai.co/x/a.png"}})  # fmt: skip

    found = providers(handler, KIE_API_KEY="kie-key")
    try:
        url = await MediaHost(found).upload(PNG, "image/png")
    finally:
        await close(found)
    assert url == "https://tempfile.redpandaai.co/x/a.png" and url.reuse_for == timedelta(hours=20)
    request = seen[0]
    assert str(request.url) == "https://kieai.redpandaai.co/api/file-stream-upload"
    assert request.headers["authorization"] == "Bearer kie-key"
    body = request.read()
    assert b'name="uploadPath"' in body and b"hf-studio" in body and b'name="file"' in body


async def test_apimart_alone_uses_the_free_three_day_tier_per_media_type():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"url": f"https://upload.apimart.ai/f/{len(seen)}", "expires_at": 1})

    found = providers(handler, APIMART_API_KEY="am-key")
    host = MediaHost(found)
    try:
        image = await host.upload(PNG, "image/png")
        audio = await host.upload(b"RIFF....WAVE", "audio/x-wav")
    finally:
        await close(found)
    assert image.reuse_for == timedelta(days=2) and audio == "https://upload.apimart.ai/f/2"
    assert [r.url.path for r in seen] == ["/v1/uploads/images", "/v1/uploads/audios"]
    assert all(r.url.params["retention_days"] == "3" for r in seen)
    assert b"Content-Type: audio/wav" in seen[1].read()  # x-wav se envía como wav, el tipo que acepta


async def test_higgsfield_goes_first_and_a_failure_falls_back_to_the_next_host():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "api.higgsfield.ai":
            return httpx.Response(401, json={"detail": "bad key"})
        return httpx.Response(200, json={"url": "https://upload.apimart.ai/f/1"})

    found = providers(handler, hf="kid:ksecret", APIMART_API_KEY="am-key", KIE_API_KEY="kie-key")
    try:
        url = await MediaHost(found).upload(PNG, "image/png")
    finally:
        await close(found)
    assert calls == ["api.higgsfield.ai", "api.apimart.ai"] and url == "https://upload.apimart.ai/f/1"


async def test_a_file_too_big_for_apimart_goes_to_kie():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "kieai.redpandaai.co"
        return httpx.Response(
            200, json={"code": 200, "data": {"downloadUrl": "https://tempfile.redpandaai.co/v.mp4"}}
        )

    found = providers(handler, APIMART_API_KEY="am-key", KIE_API_KEY="kie-key")
    try:
        url = await MediaHost(found).upload(b"\0" * (51 * 1024 * 1024), "video/mp4")
    finally:
        await close(found)
    assert url.endswith("v.mp4")


async def test_a_kie_error_inside_a_200_is_not_taken_as_a_url():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": 401, "msg": "Unauthorized"})

    found = providers(handler, KIE_API_KEY="bad")
    try:
        with pytest.raises(Exception) as err:
            await MediaHost(found).upload(PNG, "image/png")
    finally:
        await close(found)
    assert getattr(err.value, "kind", None) == "auth"


def test_a_copied_hosted_url_is_plain_text():
    url = HostedUrl("https://cdn.test/a.png", timedelta(days=1))
    assert type(copy.deepcopy({"u": url})["u"]) is str and url.reuse_for == timedelta(days=1)
