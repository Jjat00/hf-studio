"""MAGI-2.5 (Sand AI) por APIMart: fotogramas, referencias y el cobro de los videos de entrada."""

from __future__ import annotations

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.routes import with_defaults
from hf_studio.store.magi_25 import I2V, R2V, T2V, apimart
from tests.test_routes import _prices

IMG, END, VID = "https://cdn.test/a.png", "https://cdn.test/b.png", "https://cdn.test/v.mp4"


def run(model_id: str, seconds: float | None = None, **extra) -> tuple[dict, float | None]:
    logical = with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a fox", **extra})
    route, hints = apimart()[model_id], {"input_video_seconds": seconds} if seconds else {}
    if route.check:
        route.check(logical, hints)
    return route.translate(logical), route.price(logical, hints, _prices("apimart"))


def test_text_to_video():
    body, usd = run(T2V, duration=10, aspect_ratio="21:9")
    assert body == {"prompt": "a fox", "duration": 10, "resolution": "1080p", "aspect_ratio": "21:9",
                    "generate_audio": True}  # fmt: skip
    assert usd == 0.8


def test_frames_travel_in_order_and_auto_omits_the_ratio():
    body, usd = run(I2V, image_url=IMG, end_image_url=END)
    assert body["image_urls"] == [IMG, END] and "aspect_ratio" not in body and "image_url" not in body
    assert usd == 0.4
    assert run(I2V, image_url=IMG)[0]["image_urls"] == [IMG]
    assert run(I2V, image_url=IMG, aspect_ratio="9:16")[0]["aspect_ratio"] == "9:16"


def test_references_charge_their_video_seconds():
    body, usd = run(R2V, 6.4, video_urls=[VID], image_urls=[IMG])
    assert body["omni_reference_task_type"] == "reference" and body["video_urls"] == [VID]
    assert usd == round(5 * 0.08 + 6 * 0.05, 4)
    assert run(R2V, 6.4, video_urls=[VID, VID])[1] == round(5 * 0.08 + 7 * 0.05, 4)  # máximo posible
    assert run(R2V, video_urls=[VID])[1] is None  # sin duración no se adivina
    assert run(R2V, image_urls=[IMG])[1] == 0.4
    for seconds, extra in ((None, {}), (31, {"video_urls": [VID]})):
        with pytest.raises(ProviderError) as info:
            run(R2V, seconds, **extra)
        assert info.value.kind == "unsupported"
