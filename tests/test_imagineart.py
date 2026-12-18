"""Adaptador de ImagineArt contra un servidor falso (httpx.MockTransport): no gasta créditos.

Las respuestas imitan las de la documentación (202 con `data.status` en `pending`, sondeo en
`/generations/{id}/status`, errores con `message` y precios en créditos en `/cost`)."""

from __future__ import annotations

import json

import httpx
import pytest

from hf_studio.config import Settings
from hf_studio.providers import ProviderError
from hf_studio.providers.imagineart import ImagineArtProvider
from hf_studio.store.imagineart import MODELS
from tests.test_providers import mock


def settings(key: str = "im-key") -> Settings:
    return Settings(_env_file=None, provider_keys={"IMAGINE_API_KEY": key} if key else {})


async def test_submit_image_then_poll_to_completion():
    sent = []
    state = {"value": "processing"}

    def handler(request):
        assert request.headers["authorization"] == "Bearer im-key"
        if request.method == "POST":
            assert request.url.path == "/v1/image/generate"
            sent.append(json.loads(request.content))
            return httpx.Response(202, json={"status": "success", "data": {"id": "g1", "status": "pending"}})
        assert request.url.path == "/v1/generations/g1/status"
        data = {"id": "g1", "status": state["value"]}
        if state["value"] == "completed":
            data["images"] = [{"url": "https://cdn.imagine.test/out.png"}]
        return httpx.Response(200, json={"status": "success", "data": data})

    provider = ImagineArtProvider(settings(), mock(handler))
    submitted = await provider.submit_job("imagineart-2.0", {"prompt": "a fox", "aspect_ratio": "16:9"})
    assert submitted.request_id == "g1" and submitted.status == "queued"
    assert sent == [{"model": "imagineart-2.0", "input": {"prompt": "a fox", "aspect_ratio": "16:9"}}]
    assert (await provider.poll_job("g1")).status == "in_progress"
    state["value"] = "completed"
    done = await provider.poll_job("g1")
    assert done.status == "completed"
    assert done.outputs == [{"kind": "image", "url": "https://cdn.imagine.test/out.png",
                             "content_type": None}]  # fmt: skip
    await provider.aclose()


async def test_submit_video_uses_the_video_endpoint_and_failed_poll():
    paths = []

    def handler(request):
        paths.append(request.url.path)
        if request.method == "POST":
            return httpx.Response(202, json={"data": {"id": "v1", "status": "pending"}})
        return httpx.Response(200, json={"data": {"id": "v1", "status": "failed",
                                                   "error": "upstream generation error"}})  # fmt: skip

    provider = ImagineArtProvider(settings(), mock(handler))
    submitted = await provider.submit_job(
        "imagineart-frame-1.0",
        {"image_url": "https://cdn.test/face.png", "audio_url": "https://cdn.test/voice.mp3",
         "resolution": "720p"},
    )  # fmt: skip
    assert paths == ["/v1/video/generate"]
    failed = await provider.poll_job(submitted.request_id)
    assert failed.status == "failed" and failed.error == "upstream generation error"
    await provider.aclose()


@pytest.mark.parametrize(
    ("status", "message", "kind"),
    [(401, "invalid key", "auth"), (402, "out of credits", "credits"),
     (400, "aspect_ratio is not allowed", "validation"), (451, "prompt rejected", "moderation"),
     (410, "model disabled", "unsupported"), (429, "rate limit", "concurrency")],
)  # fmt: skip
async def test_submit_errors_are_classified_and_fallback_safe(status, message, kind):
    provider = ImagineArtProvider(
        settings(), mock(lambda r: httpx.Response(status, json={"status": "error", "message": message}))
    )
    with pytest.raises(ProviderError) as info:
        await provider.submit_job("imagineart-2.0", {"prompt": "x"})
    assert info.value.kind == kind and info.value.fallback_safe and info.value.provider == "imagineart"
    await provider.aclose()


async def test_unclear_submission_is_ambiguous_and_unknown_model_is_unsupported():
    provider = ImagineArtProvider(settings(), mock(lambda r: httpx.Response(503, text="oops")))
    with pytest.raises(ProviderError) as info:
        await provider.submit_job("imagineart-2.0", {"prompt": "x"})
    assert info.value.kind == "ambiguous" and not info.value.fallback_safe
    with pytest.raises(ProviderError) as info:
        await provider.submit_job("someone-elses-model", {"prompt": "x"})
    assert info.value.kind == "unsupported"
    await provider.aclose()


async def test_check_key_balance_and_invalid_key():
    def handler(request):
        assert request.url.path == "/v1/usage/balance"
        if request.headers["authorization"] == "Bearer bad":
            return httpx.Response(401, json={"status": "error", "message": "invalid key"})
        return httpx.Response(200, json={"status": "success", "data": {"credits": 1000}})

    ok = await ImagineArtProvider(settings(), mock(handler)).check_key()
    assert ok.valid is True and ok.balance_usd == 3.0
    assert (await ImagineArtProvider(settings("bad"), mock(handler)).check_key()).valid is False
    assert (await ImagineArtProvider(settings(""), mock(handler)).check_key()).valid is False


async def test_fetch_prices_converts_credits_and_factors_to_usd():
    body = {"status": "success", "data": {
        "image/generate": {
            "imagineart-2.0": {"base": 15},
            "imagineart-image-enhance": {"base": 10, "formula": "base * scale",
                                         "factors": {"scale": {"default": "2",
                                                               "values": {"2": 1, "4": 2}}}},
            "nano-banana-3": {"base": 1},
        },
        "video/generate": {
            "imagineart-frame-1.0": {"base": 6, "formula": "base * resolution * audio_url",
                                     "factors": {"audio_url": {},
                                                 "resolution": {"default": "720p",
                                                                "values": {"480p": 1, "720p": 2}}}},
            "imagineart-video-upscale": {"base": 4, "formula": "base * video_url",
                                         "factors": {"video_url": {}}},
        },
    }}  # fmt: skip
    provider = ImagineArtProvider(settings(), mock(lambda r: httpx.Response(200, json=body)))
    prices = await provider.fetch_prices()
    assert prices == {
        "imagineart-2.0": 0.045,
        "imagineart-image-enhance|2": 0.03,
        "imagineart-image-enhance|4": 0.06,
        "imagineart-frame-1.0|480p": 0.018,
        "imagineart-frame-1.0|720p": 0.036,
        "imagineart-video-upscale": 0.012,
    }
    await provider.aclose()


async def test_upload_hosts_a_file_through_the_assets_api():
    seen = []

    def handler(request):
        seen.append((request.method, request.url.host, request.url.path))
        if request.url.path == "/v1/assets/files/uploads":
            assert json.loads(request.content) == {"content_type": "image/png", "content_length": 3}
            return httpx.Response(200, json={"data": {"id": "a1", "upload_url": "https://storage.test/put"}})
        if request.url.host == "storage.test":
            assert "authorization" not in request.headers  # la URL firmada no lleva la clave
            assert request.content == b"PNG"
            return httpx.Response(200)
        assert request.url.path == "/v1/assets/files/a1/status"
        return httpx.Response(200, json={"data": {"id": "a1", "status": "finished"}})

    provider = ImagineArtProvider(settings(), mock(handler))
    assert provider.can_host("image/png", 3)
    assert await provider.upload(b"PNG", "image/png") == "https://asset.imagine.art/processed/a1"
    assert [method for method, _host, _path in seen] == ["POST", "PUT", "GET"]
    await provider.aclose()


def test_routes_declare_only_the_imagineart_models():
    routes = ImagineArtProvider.routes()
    assert set(routes) == {
        "imagineart/imagineart-2.0/text-to-image",
        "imagineart/imagineart-1.5/text-to-image",
        "imagineart/imagineart-1.5-pro/text-to-image",
        "imagineart/z-image-turbo/text-to-image",
        "imagineart/imagineart-2.0/edit",
        "imagineart/image-enhance",
        "imagineart/frame-1.0/image-to-video",
        "imagineart/video-upscale",
    }
    frame = next(m for m in MODELS if m["id"] == "imagineart/frame-1.0/image-to-video")
    assert frame["input_schema"]["properties"]["resolution"]["enum"] == ["480p", "720p"]
    out = routes["imagineart/imagineart-1.5/text-to-image"].translate(
        {"prompt": "x", "aspect_ratio": "1:1", "style": "vivid"}
    )
    assert out == {"prompt": "x", "aspect_ratio": "1:1", "style": "vivid"}
