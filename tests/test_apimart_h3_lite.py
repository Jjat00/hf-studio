"""MiniMax H3 Lite por APIMart: segunda ruta del modelo de Higgsfield, al mismo precio por segundo."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.apimart import APIMartProvider
from hf_studio.providers.routes import routes_for, with_defaults

PRICES = json.loads((Path(__file__).parent / "fixtures" / "prices_apimart.json").read_text(encoding="utf-8"))
IMG, END = "https://cdn.test/a.png", "https://cdn.test/b.png"
VID, AUD = "https://cdn.test/v.mp4", "https://cdn.test/a.mp3"
ROUTES = APIMartProvider.routes()


def run(model_id: str, hints: dict | None = None, **extra) -> tuple[dict, float | None]:
    logical = with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a fox", **extra})
    (route,) = routes_for(ROUTES, model_id)
    return route.translate(logical), route.price(logical, hints or {}, PRICES)


def refused(model_id: str, **extra) -> None:
    with pytest.raises(ProviderError) as info:
        run(model_id, **extra)
    assert info.value.kind == "unsupported"


def test_text_to_video_body_and_price_match_higgsfield():
    body, usd = run("minimax/h3-lite/text-to-video", resolution="480P")
    assert body == {"prompt": "a fox", "duration": 5, "resolution": "480P", "aspect_ratio": "16:9"}
    assert usd == 0.125  # Higgsfield /estimate: 0,125 USD los 5 s a 480P
    assert run("minimax/h3-lite/text-to-video")[1] == 0.2
    refused("minimax/h3-lite/text-to-video", aspect_ratio="auto")


def test_image_to_video_takes_the_ratio_from_the_frame():
    body, usd = run("minimax/h3-lite/image-to-video", image_url=IMG, end_image_url=END, duration=10)
    assert body == {"prompt": "a fox", "duration": 10, "resolution": "768P",
                    "first_frame_image": IMG, "last_frame_image": END}  # fmt: skip
    assert usd == 0.4
    refused("minimax/h3-lite/image-to-video")


def test_references_charge_video_seconds_and_extra_images():
    images = [f"https://cdn.test/{n}.png" for n in range(7)]
    body, usd = run("minimax/h3-lite/reference-to-video", {"input_video_seconds": 6}, image_urls=images,
                    video_urls=[VID], audio_urls=[AUD])  # fmt: skip
    assert body["image_urls"] == images and body["video_urls"] == [VID] and body["audio_urls"] == [AUD]
    assert usd == round(11 * 0.04 + 2 * 0.02, 4)
    assert run("minimax/h3-lite/reference-to-video", image_urls=[IMG], video_urls=[VID])[1] is None
    refused("minimax/h3-lite/reference-to-video", audio_urls=[AUD])


def test_a_missing_surcharge_rate_leaves_the_price_unknown():
    model_id = "minimax/h3-lite/reference-to-video"
    logical = with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a fox"})
    logical |= {"image_urls": [f"https://cdn.test/{n}.png" for n in range(7)], "video_urls": [VID]}
    (route,) = routes_for(ROUTES, model_id)
    hints = {"input_video_seconds": 6}
    assert route.price(logical, hints, PRICES) == 0.48
    for key in ("MiniMax-H3-Lite|input:image", "MiniMax-H3-Lite|input:video:768P"):
        partial = {k: v for k, v in PRICES.items() if k != key}
        assert route.price(logical, hints, partial) is None, key


def test_more_than_15_seconds_of_reference_video_leaves_apimart_out():
    model_id = "minimax/h3-lite/reference-to-video"
    (route,) = routes_for(ROUTES, model_id)
    logical = {"prompt": "a fox", "video_urls": [VID, VID, VID]}
    route.check(logical, {"input_video_seconds": 15})
    with pytest.raises(ProviderError) as info:
        route.check(logical, {"input_video_seconds": 18})
    assert info.value.kind == "unsupported"


def test_highspeed_backs_up_higgsfield_with_its_own_rates():
    body, usd = run("minimax/h3-highspeed/text-to-video", aspect_ratio="9:16")
    assert body["aspect_ratio"] == "9:16" and usd == 0.3
    refused("minimax/h3-highspeed/text-to-video")  # «auto» por defecto
    body, _ = run("minimax/h3-highspeed/image-to-video", end_image_url=END)
    assert body["last_frame_image"] == END and "first_frame_image" not in body
    refused("minimax/h3-highspeed/image-to-video")
    images = [f"https://cdn.test/{n}.png" for n in range(6)]
    body, usd = run("minimax/h3-highspeed/reference-to-video", {"input_video_seconds": 4}, image_urls=images,
                    video_urls=[VID], resolution="480P")  # fmt: skip
    assert body["aspect_ratio"] == "adaptive"
    assert usd == round(9 * 0.04 + 0.03, 4)
