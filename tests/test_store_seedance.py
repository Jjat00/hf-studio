"""Seedance 1.0 y 2.0 Fast/Mini en las tiendas (`store/seedance.py`). Sin gastar créditos."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.routes import with_defaults
from hf_studio.store import seedance as s

FIXTURES = Path(__file__).parent / "fixtures"
PRICES = {
    name: json.loads((FIXTURES / f"prices_{name}.json").read_text(encoding="utf-8")) for name in ("apimart",)
}
IMG, END, VID = "https://cdn.test/a.png", "https://cdn.test/b.png", "https://cdn.test/r.mp4"
ROUTES = {"apimart": s.apimart()}


def logical(model_id: str, **extra) -> dict:
    return with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a fox", **extra})


def body(provider: str, model_id: str, **extra) -> dict:
    return ROUTES[provider][model_id].translate(logical(model_id, **extra))


def price(provider: str, model_id: str, hints: dict | None = None, **extra) -> float | None:
    return ROUTES[provider][model_id].price(logical(model_id, **extra), hints or {}, PRICES[provider])


def refused(provider: str, model_id: str, **extra) -> None:
    with pytest.raises(ProviderError) as info:
        body(provider, model_id, **extra)
    assert info.value.kind == "unsupported"


def test_models_and_routes():
    ids = {m["id"] for m in s.MODELS}
    assert len(ids) == 10
    assert not any("seedance-1.5" in i for i in ids)  # retirado de KIE y APIMart (2026-11-11 y 2026-11-12)
    assert not any(i.startswith(("bytedance/seedance-2.0/", "bytedance/seedance-2.5/")) for i in ids)
    assert set(ROUTES["apimart"]) == ids


def test_seedance_1_0():
    pro = "bytedance/seedance-1.0-pro/image-to-video"
    assert body("apimart", pro, image_url=IMG, end_image_url=END, duration=7) == {
        "prompt": "a fox", "duration": 7, "resolution": "720p",
        "image_with_roles": [{"url": IMG, "role": "first_frame"}, {"url": END, "role": "last_frame"}],
    }  # fmt: skip
    assert price("apimart", pro, image_url=IMG) == pytest.approx(0.22)
    refused("apimart", pro, image_url=IMG, camera_fixed=True)  # APIMart no fija la cámara
    refused("apimart", "bytedance/seedance-1.0-pro-fast/image-to-video", image_url=IMG, end_image_url=END)


def test_seedance_2_0_fast_and_mini():
    t2v = "bytedance/seedance-2.0-fast/text-to-video"
    assert body("apimart", t2v, aspect_ratio="9:16") == {
        "prompt": "a fox", "duration": 5, "resolution": "720p", "generate_audio": True, "size": "9:16",
    }  # fmt: skip
    assert price("apimart", t2v) == pytest.approx(0.428)
    i2v = "bytedance/seedance-2.0-mini/image-to-video"
    assert body("apimart", i2v, image_url=IMG)["size"] == "adaptive"
    ref = "bytedance/seedance-2.0-mini/reference-to-video"
    # Con video de referencia se cobra la entrada más la salida, a la tarifa «-input»
    assert price("apimart", ref, {"input_video_seconds": 4}, video_urls=[VID]) == pytest.approx(
        0.02376 * 9, abs=1e-4
    )
    assert price("apimart", ref, video_urls=[VID]) is None  # sin la duración del video no hay precio
    refused("apimart", t2v, seed=1)
