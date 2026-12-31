"""Qwen Image 3.5 por fal.ai, APIMart y KIE: medidas y precio por tramo, salida y entrada."""

from __future__ import annotations

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.routes import with_defaults
from hf_studio.store.qwen_image_35 import EDIT, RATIOS, T2I, apimart, fal, kie, pixels
from tests.test_routes import _prices

IMG = "https://cdn.test/a.png"


def run(model_id: str, store=fal, **extra) -> tuple[dict, float | None]:
    logical = with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a poster", **extra})
    route = store()[model_id]
    return route.translate(logical), route.price(logical, {}, _prices(store.__name__))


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


def test_apimart_takes_exact_pixels_and_follows_the_image_on_auto():
    body, usd = run(
        T2I, apimart, aspect_ratio="9:21", resolution="2k", num_images=2, background="transparent"
    )
    size = pixels("9:21", "2k")
    assert body == {"prompt": "a poster", "size": f"{size['width']}x{size['height']}", "n": 2, "force_rgba": True,
                    "prompt_extend": True}  # fmt: skip
    assert usd == round(0.0235296 * 2, 4)
    body, usd = run(EDIT, apimart, image_urls=[IMG, IMG], consistent_edit=True)
    assert body == {"prompt": "a poster", "resolution": "1K", "n": 1, "force_rgba": False, "prompt_extend": True,
                    "image_urls": [IMG, IMG], "consistent_edit": True}  # fmt: skip
    assert usd == round(0.0118 + 0.0147, 4)
    # sin el importe por imagen de entrada no se cotiza de menos
    assert apimart()[EDIT].price({"image_urls": [IMG]}, {}, {"qwen-image-3.5|1K": 0.0117648}) is None


def test_kie_uses_its_ratios_and_charges_inputs():
    body, usd = run(T2I, kie, aspect_ratio="16:9", resolution="2k")
    assert body == {"prompt": "a poster", "image_size": "16:9", "resolution": "2K", "n": 1, "force_rgba": False,
                    "prompt_extend": True}  # fmt: skip
    assert usd == 0.024
    body, usd = run(EDIT, kie, image_urls=[IMG], aspect_ratio="1:1", num_images=2)
    assert body["image_urls"] == [IMG] and usd == 0.032


@pytest.mark.parametrize(("store", "extra"), [
    (kie, {"aspect_ratio": "9:21"}), (kie, {}),  # sin 9:21 ni «auto»
    (apimart, {"output_format": "webp"}), (kie, {"output_format": "jpeg", "aspect_ratio": "1:1"}),
    (apimart, {"background": "transparent", "consistent_edit": True}),
    (kie, {"background": "transparent", "consistent_edit": True, "aspect_ratio": "1:1"}),
])  # fmt: skip
def test_what_the_stores_cannot_reproduce(store, extra):
    with pytest.raises(ProviderError) as info:
        run(EDIT, store, image_urls=[IMG], **extra)
    assert info.value.kind == "unsupported"
