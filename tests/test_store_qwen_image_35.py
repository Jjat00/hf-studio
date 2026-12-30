"""Qwen Image 3.5 por fal.ai: medidas en píxeles y precio por tramo, salida y entrada."""

from __future__ import annotations

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.routes import with_defaults
from hf_studio.store.qwen_image_35 import EDIT, RATIOS, T2I, fal, pixels
from tests.test_routes import _prices

IMG = "https://cdn.test/a.png"


def run(model_id: str, **extra) -> tuple[dict, float | None]:
    logical = with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a poster", **extra})
    route = fal()[model_id]
    return route.translate(logical), route.price(logical, {}, _prices("fal"))


def test_sizes_stay_inside_their_price_tier():
    for ratio in RATIOS:
        small, big = (pixels(ratio, tier) for tier in ("1k", "2k"))
        assert 512 * 512 <= small["width"] * small["height"] <= 2_250_000
        assert 2_250_000 < big["width"] * big["height"] <= 2048 * 2048
        assert not any(side % 16 for side in (*small.values(), *big.values()))


def test_text_to_image():
    body, usd = run(T2I, aspect_ratio="1:1", resolution="2k", num_images=2)
    assert body["image_size"] == {"width": 2048, "height": 2048} and "resolution" not in body
    assert usd == 0.048
    assert run(T2I)[1] == 0.012
    assert run(T2I, background="transparent")[0]["background"] == "transparent"


def test_edit_adds_each_input_and_quotes_auto_at_the_top_rate():
    body, usd = run(EDIT, image_urls=[IMG, IMG])
    assert "image_size" not in body and "aspect_ratio" not in body and usd == 0.04
    assert run(EDIT, image_urls=[IMG], aspect_ratio="16:9")[1] == 0.02


@pytest.mark.parametrize("extra", [
    {"background": "transparent", "output_format": "jpeg"},
    {"background": "transparent", "consistent_edit": True},
    {"resolution": "2k"},
])  # fmt: skip
def test_combinations_fal_rejects(extra):
    with pytest.raises(ProviderError) as info:
        run(EDIT, image_urls=[IMG], **extra)
    assert info.value.kind == "unsupported"


def test_a_new_billing_unit_leaves_the_price_unknown():
    assert fal()[T2I].price({"prompt": "x"}, {}, {T2I: 0.012}) is None
