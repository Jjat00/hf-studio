"""Ideogram V3 e Ideogram Character en KIE (`store/ideogram.py`). Sin gastar créditos."""

from __future__ import annotations

import pytest

from hf_studio.providers import ProviderError
from hf_studio.providers.registry import PROVIDERS
from tests.test_routes import _prices, route_of, sample


def test_ideogram_v3_text_to_image_body_and_price():
    mid = "ideogram/v3/text-to-image"
    route = route_of("kie", mid)
    logical = sample(mid)
    assert route.translate(logical) == {
        "prompt": "a red fox running through snow", "rendering_speed": "BALANCED", "style": "AUTO",
        "expand_prompt": True, "image_size": "square_hd",
    }  # fmt: skip
    assert route.price(logical, {}, _prices("kie")) == 0.035
    assert route.price({**logical, "rendering_speed": "TURBO"}, {}, _prices("kie")) == 0.0175
    assert mid not in PROVIDERS["apimart"].routes()


def test_ideogram_character_sends_the_character_as_a_list_and_counts_as_text():
    mid = "ideogram/v3/character-remix"
    route = route_of("kie", mid)
    logical = {
        **sample(mid),
        "num_images": 2,
        "rendering_speed": "QUALITY",
        "image_urls": ["https://x/style.png"],
    }
    out = route.translate(logical)
    assert out["reference_image_urls"] == ["https://example.com/hf-studio-placeholder.png"]
    assert (
        out["num_images"] == "2" and out["image_urls"] == ["https://x/style.png"] and out["strength"] == 0.8
    )
    assert "character_image_url" not in out
    assert route.price(logical, {}, _prices("kie")) == 0.24
    edit = route_of("kie", "ideogram/v3/character-edit").translate(sample("ideogram/v3/character-edit"))
    assert edit["mask_url"].endswith(".png") and edit["image_url"].endswith(".png")


def test_ideogram_fields_from_other_variants_are_unsupported():
    for mid, extra in (("ideogram/v3/edit", {"num_images": 2}), ("ideogram/v3/text-to-image", {"num_images": 2}),
                       ("ideogram/v3/character-edit", {"image_size": "square"})):  # fmt: skip
        logical = {**sample(mid), **extra}
        with pytest.raises(ProviderError) as info:
            route_of("kie", mid).translate(logical, frozenset(logical))
        assert info.value.kind == "unsupported"


def test_ideogram_46_dev_on_kie():
    from hf_studio.catalog import get_catalog
    from tests.test_routes import _prices, route_of, sample

    kie, text, edit = _prices("kie"), "ideogram/v4.6-dev/text-to-image", "ideogram/v4.6-dev/edit"
    route = route_of("kie", text)
    assert route.translate(sample(text))["image_size"] == "auto"
    assert route.price(sample(text), {}, kie) == 0.025
    big = {**sample(text), "width": 3072, "height": 2048}
    assert route.translate(big)["image_size"] == {
        "width": 3072,
        "height": 2048,
    } and "width" not in route.translate(big)
    assert route.price(big, {}, kie) == 0.05
    with pytest.raises(ProviderError):
        route.translate({**sample(text), "width": 4096, "height": 512})  # más de 6:1
    assert get_catalog().validate(text, {"prompt": "x", "width": 1024})  # el alto va con el ancho
    route = route_of("kie", edit)
    assert route.price(sample(edit), {}, kie) == 0.05  # «auto» sin medir: la tarifa alta
    assert route.price(sample(edit), {"input_image_pixels": 1024 * 1024}, kie) == 0.025
    assert route.price({**sample(edit), "image_size": "square_hd"}, {}, kie) == 0.025
