"""FLUX 3.1 en fal.ai y APIMart (`store/flux31.py`): video e imagen. Sin gastar créditos."""

from __future__ import annotations

import pytest

from hf_studio.providers import ProviderError
from hf_studio.store import flux31 as f
from tests.test_routes import _prices, route_of, sample

FAL = _prices("fal")
T2V, R2V = "black-forest-labs/flux-3.1/text-to-video", "black-forest-labs/flux-3.1/reference-to-video"
FAST_T2V = "black-forest-labs/flux-3.1-fast/text-to-video"


def test_every_model_has_its_endpoint():
    assert len(f.MODELS) == 10 and {m["id"] for m in f.MODELS} == set(f.fal())
    assert route_of("fal", FAST_T2V).model == "blackforestlabs/flux-3.1/fast/text-to-video"
    assert route_of("fal", "black-forest-labs/flux-3.1/edit").model == "blackforestlabs/flux-3.1/edit-image"


def test_video_prices_follow_the_current_offer():
    route, logical = route_of("fal", T2V), {**sample(T2V), "duration": 10}
    assert route.price(logical, {}, FAL) == 0.9  # oferta: 25 % menos que 0,12 USD/s
    assert route.price({**logical, "resolution": "2160p"}, {}, FAL) == 3.075  # 25 % menos que 0,41
    endpoint = route.model
    assert route.price(logical, {}, {endpoint: 0.06}) == 0.6  # la de 50 %
    assert route.price({**logical, "resolution": "1080p"}, {}, {endpoint: 0.12}) == 2.2  # sin oferta
    assert route.price(logical, {}, {endpoint: 0.07}) is None  # otra tarifa: no se adivina
    assert route.price(logical, {}, {}) is None
    assert route_of("fal", FAST_T2V).price({**sample(FAST_T2V), "duration": 10}, {}, FAL) == 0.75


def test_references_are_free_and_at_most_eight():
    route = route_of("fal", R2V)
    logical = {**sample(R2V), "duration": 10, "video_urls": ["https://cdn.test/v.mp4"]}
    assert route.price(logical, {"input_video_seconds": 20}, FAL) == 0.975
    assert route.translate(logical)["video_urls"] == ["https://cdn.test/v.mp4"]
    route.check({"image_urls": ["x"] * 8}, {})
    with pytest.raises(ProviderError):
        route.check({"image_urls": ["x"] * 8, "audio_urls": ["y"]}, {})


def test_image_prices():
    for mid, expected in (
        ("black-forest-labs/flux-3.1/text-to-image", (0.03, 0.06, 0.28)),
        ("black-forest-labs/flux-3.1-fast/edit", (0.015, 0.04, 0.11)),
    ):
        route = route_of("fal", mid)
        assert (
            tuple(route.price({**sample(mid), "resolution": r}, {}, FAL) for r in ("1k", "2k", "4k"))
            == expected
        )
        assert route.price(sample(mid), {}, {route.model: 0.5}) is None
    offer = route_of("fal", "black-forest-labs/flux-3.1/text-to-image")
    assert (
        offer.price(sample("black-forest-labs/flux-3.1/text-to-image"), {}, {offer.model: 0.0225}) == 0.0225
    )


def test_apimart_bodies_and_prices():
    prices = _prices("apimart")
    video = "black-forest-labs/flux-3.1-fast/image-to-video"
    asked = {**sample(video), "resolution": "1440p"}
    route = route_of("apimart", video)
    assert route.translate(asked) == {
        "prompt": asked["prompt"], "duration": 5, "resolution": "qhd", "aspect_ratio": "auto", "mode": "fast",
        "first_frame_image": asked["image_url"],
    }  # fmt: skip
    assert route.price(asked, {}, prices) == 1.3  # 0,26 USD/s
    refs = "black-forest-labs/flux-3.1/reference-to-video"
    assert route_of("apimart", refs).price({**sample(refs), "resolution": "2160p"}, {}, prices) == 2.2
    with pytest.raises(ProviderError):
        route_of("apimart", refs).check({"image_urls": ["x"] * 5, "video_urls": ["x"] * 4}, {})
    edit = "black-forest-labs/flux-3.1/edit"
    asked = {**sample(edit), "resolution": "4k"}
    assert route_of("apimart", edit).translate(asked) == {
        "prompt": asked["prompt"], "image_urls": asked["image_urls"], "output_format": "jpeg", "mode": "quality",
        "resolution": "16MP", "aspect_ratio": "match_first_image",
    }  # fmt: skip
    assert route_of("apimart", edit).price(asked, {}, prices) == 0.28
    with pytest.raises(ProviderError):  # APIMart no expande el prompt
        route_of("apimart", edit).translate({**asked, "enable_prompt_expansion": True})
