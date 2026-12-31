"""Midjourney en APIMart: ruta de envío propia, versiones niji y precio por versión y velocidad."""

from __future__ import annotations

import json

import httpx
import pytest

from hf_studio.providers import ProviderError
from hf_studio.providers.apimart import APIMartProvider
from hf_studio.store.midjourney import MODEL_ID, apimart
from tests.test_providers import KEYS, mock, settings
from tests.test_routes import _prices, sample

ROUTE = apimart()[MODEL_ID]


def test_typical_request_and_price():
    logical = sample(MODEL_ID)
    out = ROUTE.translate(logical, frozenset({"prompt"}))
    assert out == {"prompt": "a red fox running through snow", "version": "7", "size": "1:1", "speed": "fast"}
    assert ROUTE.price(logical, {}, _prices("apimart")) == 0.055


def test_niji_raw_and_relax():
    logical = {**sample(MODEL_ID), "version": "niji 6", "raw": True, "speed": "relax", "stylize": 250}
    out = ROUTE.translate(logical, frozenset(logical))
    assert out["niji"] is True and out["version"] == "6" and out["style"] == "raw" and "raw" not in out
    assert out["stylize"] == 250
    assert ROUTE.price(logical, {}, _prices("apimart")) == 0.045


def test_niji_8_and_turbo_billed_as_fast_on_v8():
    prices = _prices("apimart")
    logical = {**sample(MODEL_ID), "version": "niji 8", "raw": True, "speed": "turbo"}
    out = ROUTE.translate(logical, frozenset(logical))
    assert out["niji"] is True and out["version"] == "8" and out["raw"] is True and "style" not in out
    assert ROUTE.price(logical, {}, prices) == 0.055
    v82 = {**sample(MODEL_ID), "version": "8.2", "raw": True, "speed": "turbo"}
    out = ROUTE.translate(v82, frozenset(v82))
    assert out["version"] == "8.2" and out["raw"] is True and "style" not in out
    assert ROUTE.price(v82, {}, prices) == 0.055
    assert ROUTE.price({**v82, "version": "7"}, {}, prices) == 0.1


def test_v9_runs_in_fast_and_charges_hd_and_thinking():
    prices = _prices("apimart")
    logical = {**sample(MODEL_ID), "version": "9", "speed": "turbo", "raw": True}
    for extra, usd in (({}, 0.05), ({"hd": True}, 0.1), ({"thinking": True}, 0.125),
                       ({"hd": True, "thinking": True}, 0.175)):  # fmt: skip
        out = ROUTE.translate({**logical, **extra}, frozenset(logical))
        assert out["version"] == "9" and out["speed"] == "fast" and out["raw"] is True
        assert {k for k in ("hd", "thinking") if k in out} == set(extra)
        assert ROUTE.price({**logical, **extra}, {}, prices) == usd
    for bad in ({**logical, "speed": "relax"}, {**logical, "version": "8.2", "hd": True}):
        with pytest.raises(ProviderError) as info:
            ROUTE.translate(bad, frozenset(bad))
        assert info.value.kind == "unsupported"


async def test_submits_to_the_midjourney_route_and_polls_the_unified_task():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        if request.method == "POST":
            assert json.loads(request.content)["prompt"] == "p"
            return httpx.Response(200, json={"code": 200, "data": [{"status": "submitted", "task_id": "t1"}]})
        images = [{"url": [f"https://cdn.test/mj_{n}.png"]} for n in range(4)]
        return httpx.Response(
            200, json={"code": 200, "data": {"status": "completed", "result": {"images": images}}}
        )

    provider = APIMartProvider(settings(**KEYS), mock(handler))
    submitted = await provider.submit_job("midjourney", {"prompt": "p", "version": "7"})
    polled = await provider.poll_job(submitted.request_id)
    assert seen == [("POST", "/v1/midjourney/generations"), ("GET", "/v1/tasks/t1")]
    assert len(polled.outputs) == 4 and polled.outputs[0]["kind"] == "image"
