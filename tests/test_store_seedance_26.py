"""Seedance 2.6 (`store/seedance_26.py`): cuerpos y precios en APIMart y fal.ai. Sin gastar créditos."""

from __future__ import annotations

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.routes import with_defaults
from hf_studio.store import seedance_26 as s
from tests.test_routes import _prices, route_of

IMG, END = "https://cdn.test/a.png", "https://cdn.test/b.png"
VID, AUD = "https://cdn.test/clip.mp4", "https://cdn.test/a.mp3"
PRICES = {name: _prices(name) for name in ("apimart", "fal")}


def logical(mid: str, **extra) -> dict:
    return with_defaults(get_catalog().get(mid)["input_schema"], {"prompt": "a fox", **extra})


def body(provider: str, mid: str, **extra) -> dict:
    return route_of(provider, mid).translate(logical(mid, **extra))


def price(provider: str, mid: str, seconds: float | None = None, **extra) -> float | None:
    hints = {"input_video_seconds": seconds} if seconds else {}
    return route_of(provider, mid).price(logical(mid, **extra), hints, PRICES[provider])


def test_models_and_routes():
    ids = {m["id"] for m in s.MODELS}
    assert ids == {s.T2V, s.I2V, s.R2V, s.EDIT, s.EXTEND}
    assert set(s.apimart()) == set(s.fal()) == ids
    assert all(get_catalog().get(i)["store"] for i in ids)
    assert get_catalog().get(s.T2V)["input_schema"]["properties"]["resolution"]["enum"] == [
        "720p",
        "1080p",
        "4k",
    ]


def test_apimart_bodies():
    base = {"prompt": "a fox", "resolution": "720p", "generate_audio": True, "output_format": "mp4"}
    assert body("apimart", s.T2V) == {**base, "duration": 5, "size": "16:9"}
    frames = body("apimart", s.I2V, image_url=IMG, end_image_url=END)
    assert [f["role"] for f in frames["image_with_roles"]] == ["first_frame", "last_frame"]
    assert frames["size"] == "adaptive" and "image_url" not in frames
    assert body("apimart", s.EDIT, video_url=VID, image_urls=[IMG]) == {
        **base, "video_urls": [VID], "image_urls": [IMG], "omni_reference_task_type": "edit", "duration": -1,
        "size": "adaptive",
    }  # fmt: skip
    assert body("apimart", s.EXTEND, video_url=VID)["omni_reference_task_type"] == "extend"


def test_fal_bodies():
    text = body("fal", s.T2V, duration=12, resolution="4k")
    assert text["duration"] == "12" and text["resolution"] == "4k" and text["aspect_ratio"] == "16:9"
    frames = body("fal", s.I2V, image_url=IMG, end_image_url=END)
    assert frames["image_url"] == IMG and frames["end_image_url"] == END and frames["aspect_ratio"] == "auto"
    reference = body("fal", s.R2V, audio_urls=[AUD])
    assert reference["task"] == "reference" and reference["audio_urls"] == [AUD]
    edit = body("fal", s.EDIT, video_url=VID)
    assert (edit["task"], edit["video_urls"], edit["duration"]) == ("editing", [VID], "auto")
    extend = body("fal", s.EXTEND, video_url=VID, duration=6)
    assert (extend["task"], extend["duration"]) == ("extension", "6") and "video_url" not in extend


def test_prices():
    assert price("apimart", s.T2V) == pytest.approx(5 * 0.25272)
    assert price("apimart", s.T2V, resolution="4k") == pytest.approx(5 * 1.01088)
    assert price("apimart", s.R2V, 6, video_urls=[VID], duration=8) == pytest.approx(14 * 0.1512)
    # fal: 1280 × 720 × 24 / 1024 = 21.600 tokens por segundo
    assert price("fal", s.T2V) == pytest.approx(5 * 21.6 * 0.0234)
    assert price("fal", s.T2V, resolution="1080p") == pytest.approx(5 * 48.6 * 0.0256)
    assert price("fal", s.T2V, resolution="4k") == pytest.approx(5 * 194.4 * 0.0104)
    assert price("fal", s.EXTEND, 10, video_url=VID) == pytest.approx(15 * 21.6 * 0.0140, abs=1e-4)
    for provider in ("apimart", "fal"):
        assert price(provider, s.EDIT, video_url=VID) is None  # falta la duración del video
        assert route_of(provider, s.T2V).settles_later
    # Editar cobra el video dos veces: como entrada y como salida
    assert price("apimart", s.EDIT, 10, video_url=VID) == pytest.approx(20 * 0.1512)
    assert price("fal", s.EDIT, 10, video_url=VID) == pytest.approx(20 * 21.6 * 0.0140, abs=1e-4)
    edit = route_of("apimart", s.EDIT)
    held = edit.reserve(logical(s.EDIT, video_url=VID), {"input_video_seconds": 10}, PRICES["apimart"])
    assert held == pytest.approx(40 * 0.1512)
    assert route_of("fal", s.T2V).price(logical(s.T2V), {}, {s.T2V: 0.03}) is None  # fal cambió la tarifa


def test_limits():
    for provider in ("apimart", "fal"):
        edit = route_of(provider, s.EDIT)
        edit.check({}, {"input_video_seconds": 30})
        for seconds in (3, 31):
            with pytest.raises(ProviderError, match="Seedance 2.6"):
                edit.check({}, {"input_video_seconds": seconds})
    with pytest.raises(ProviderError):
        route_of("fal", s.R2V).check(
            {"image_urls": [IMG] * 30, "video_urls": [VID] * 10, "audio_urls": [AUD] * 11}, {}
        )
