"""MAGI-2 (Sand AI) por APIMart (mismo precio que Higgsfield) y KIE (un 10 % más)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.routes import routes_for, with_defaults
from hf_studio.store import magi

PRICES = json.loads((Path(__file__).parent / "fixtures" / "prices_apimart.json").read_text(encoding="utf-8"))
IMG, END = "https://cdn.test/a.png", "https://cdn.test/b.png"
VID = "https://cdn.test/v.mp4"
ROUTES = magi.apimart()


def run(model_id: str, **extra) -> tuple[dict, float | None]:
    logical = with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a fox", **extra})
    (route,) = routes_for(ROUTES, model_id)
    return route.translate(logical), route.price(logical, {}, PRICES)


def refused(model_id: str, **extra) -> None:
    with pytest.raises(ProviderError) as info:
        run(model_id, **extra)
    assert info.value.kind == "unsupported"


def test_every_magi_model_has_an_apimart_route():
    ids = [m["id"] for m in get_catalog().models.values() if m["id"].startswith("sand/magi-2/")]
    assert sorted(ids) == sorted(ROUTES)


def test_text_to_video_body_and_price():
    body, usd = run("sand/magi-2/text-to-video", duration=10, aspect_ratio="21:9")
    assert body == {"prompt": "a fox", "duration": 10, "resolution": "1080p", "aspect_ratio": "21:9",
                    "generate_audio": True}  # fmt: skip
    assert usd == 0.8
    assert run("sand/magi-2/text-to-video")[1] == 0.4  # 5 s por defecto
    refused("sand/magi-2/text-to-video", seed=3_000_000_000)


def test_image_to_video_uses_frame_fields():
    body, _ = run("sand/magi-2/image-to-video", image_url=IMG, end_image_url=END)
    assert body["first_frame_image"] == IMG and body["last_frame_image"] == END
    assert "image_url" not in body
    refused("sand/magi-2/image-to-video", image_url=IMG, aspect_ratio="21:9")


def test_reference_to_video_marks_reference_mode():
    body, usd = run("sand/magi-2/reference-to-video", image_urls=[IMG], video_urls=[VID], duration=8)
    assert body["omni_reference_task_type"] == "reference"
    assert body["image_urls"] == [IMG] and body["video_urls"] == [VID]
    assert usd == 0.64


def test_apimart_needs_a_prompt_in_every_mode():
    refused("sand/magi-2/image-to-video", prompt=None, image_url=IMG)
    refused("sand/magi-2/reference-to-video", prompt="  ", image_urls=[IMG])


def test_kie_bodies_and_price():
    routes = magi.kie()
    prices = json.loads((Path(__file__).parent / "fixtures" / "prices_kie.json").read_text(encoding="utf-8"))

    def body(mode: str, **extra) -> dict:
        asked = {"prompt": "a fox", **extra}
        schema = get_catalog().get(f"sand/magi-2/{mode}")["input_schema"]
        return routes[f"sand/magi-2/{mode}"].translate(with_defaults(schema, asked), frozenset(asked))

    base = {"prompt": "a fox", "duration": 5, "resolution": "1080p", "generate_audio": True}
    assert body("text-to-video") == {**base, "aspect_ratio": "16:9"}
    assert body("image-to-video", image_url=IMG, end_image_url=END) == {
        **base, "first_frame_url": IMG, "last_frame_url": END,
    }  # fmt: skip
    assert body("reference-to-video", image_urls=[IMG], video_urls=[VID]) == {
        **base, "aspect_ratio": "16:9", "reference_image_urls": [IMG], "reference_video_urls": [VID],
    }  # fmt: skip
    for bad in ({"aspect_ratio": "1:1"}, {"prompt": " "}, {"seed": 3_000_000_000}):
        with pytest.raises(ProviderError):
            body("image-to-video", image_url=IMG, **bad)
    assert routes["sand/magi-2/text-to-video"].price({"duration": 10}, {}, prices) == 0.88
    with pytest.raises(ProviderError):
        routes["sand/magi-2/reference-to-video"].check({}, {"input_video_seconds": 31})
