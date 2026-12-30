"""Bach 1.0 Pro (Film y Ads) por APIMart: tareas, límites de referencias y cobro de los videos de entrada."""

from __future__ import annotations

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.routes import with_defaults
from hf_studio.store.bach import apimart
from tests.test_routes import _prices

IMG, END, VID = "https://cdn.test/a.png", "https://cdn.test/b.png", "https://cdn.test/v.mp4"


def run(mode: str, seconds: float | None = None, variant: str = "film", **extra) -> tuple[dict, float | None]:
    model_id = f"bach/1.0-pro/{variant}/{mode}"
    logical = with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a fox", **extra})
    route, hints = apimart()[model_id], {"input_video_seconds": seconds} if seconds else {}
    if route.check:
        route.check(logical, hints)
    return route.translate(logical), route.price(logical, hints, _prices("apimart"))


def refused(mode: str, seconds: float | None = None, **extra) -> None:
    with pytest.raises(ProviderError) as info:
        run(mode, seconds, **extra)
    assert info.value.kind == "unsupported"


def test_text_and_frames():
    body, usd = run("text-to-video", variant="ads", resolution="4k", duration=10)
    assert body["task"] == "t2v" and body["resolution"] == "4k" and body["aspect_ratio"] == "16:9"
    assert usd == 1.92
    assert apimart()["bach/1.0-pro/ads/text-to-video"].model == "Bach-1.0-Pro-Ads"
    body, usd = run("image-to-video", image_url=IMG, end_image_url=END)
    assert (body["task"], body["aspect_ratio"]) == ("i2v", "auto")
    assert (body["image_url"], body["end_image_url"]) == (IMG, END)
    assert usd == 0.48


def test_references_charge_input_seconds_and_have_limits():
    body, usd = run("reference-to-video", 6.2, image_urls=[IMG], video_urls=[VID])
    assert body["task"] == "r2v" and "task_mode" not in body and "audio_urls" not in body
    assert usd == round((5 + 7) * 0.096, 4)
    assert run("reference-to-video", video_urls=[VID])[1] is None
    refused("reference-to-video", audio_urls=["https://cdn.test/a.mp3"])
    refused("reference-to-video", image_urls=[IMG] * 10)
    assert run("reference-to-video", image_urls=[IMG] * 10, duration=20)[1] == 1.92
    refused("reference-to-video", 17, video_urls=[VID])


def test_edit_inherits_length_and_charges_twice():
    body, usd = run("video-edit", 5, video_url=VID)
    assert body["task"] == "r2v" and body["task_mode"] == "edit" and body["video_urls"] == [VID]
    assert not {"duration", "aspect_ratio", "video_url"} & set(body)
    assert usd == 0.96
    assert run("video-edit", video_url=VID)[1] is None
    refused("video-edit", 4, video_url=VID)
