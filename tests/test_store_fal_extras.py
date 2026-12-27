"""Mischief 2, Fabric 2.0, Meshy T3 Preview, H3 Max en bucle y capas de Ideogram 4.6 en fal.ai: cuerpos y precios. Sin gastar créditos."""

from __future__ import annotations

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.fal import extract_outputs
from hf_studio.providers.routes import with_defaults
from hf_studio.store import avatars, ideogram_v46, minimax, mischief
from tests.test_routes import _prices, route_of

FAL = _prices("fal")
IMG, AUD = "https://cdn.test/a.png", "https://cdn.test/a.mp3"


def logical(mid: str, **asked) -> dict:
    return with_defaults(get_catalog().get(mid)["input_schema"], asked)


def test_mischief():
    route = route_of("fal", mischief.T2V)
    assert route.translate(logical(mischief.T2V, prompt="a fox", duration=10)) == {
        "prompt": "a fox", "duration": "10", "aspect_ratio": "16:9", "audio": True, "prompt_processing": "enhanced",
    }  # fmt: skip
    asked = logical(
        mischief.I2V, prompt="a fox", image_url=IMG, enable_prompt_expansion=False, generate_audio=False
    )
    body = route_of("fal", mischief.I2V).translate(asked)
    assert (body["image_url"], body["audio"], body["prompt_processing"]) == (IMG, False, "original")
    assert route.price(logical(mischief.T2V, duration=15), {}, FAL) == 0.3
    assert route.price(logical(mischief.T2V), {}, {route.model: 0.01}) is None  # otra unidad: no se adivina
    with pytest.raises(ProviderError):  # sin prompt, fal usaría el de su ejemplo
        route.translate(logical(mischief.T2V, prompt="  "))


def test_fabric_is_billed_by_audio_seconds():
    route = route_of("fal", avatars.FABRIC)
    asked = {"image_url": IMG, "audio_url": AUD}
    assert route.translate(logical(avatars.FABRIC, **asked)) == {**asked, "resolution": "720p"}
    assert route.price(asked, {"input_audio_seconds": 12.5}, FAL) == 1.25
    assert route.price(asked, {}, FAL) is None


def test_meshy_t3():
    route = route_of("fal", "meshy/t3-preview/image-to-3d")
    asked = logical("meshy/t3-preview/image-to-3d", image_url=IMG)
    assert route.translate(asked)["topology"] == "quad"
    assert [route.price({**asked, **extra}, {}, FAL) for extra in (
        {}, {"should_texture": False}, {"texture_resolution": "8k"},
    )] == [0.8, 0.4, 1.0]  # fmt: skip
    route.check({**asked, "topology": "triangle", "target_polycount": 30000}, {})
    with pytest.raises(ProviderError, match="15,000"):
        route.check({**asked, "target_polycount": 20000}, {})


def test_h3_max_loop():
    text, image = route_of("fal", minimax.LOOP_T2V), route_of("fal", minimax.LOOP_I2V)
    asked = logical(minimax.LOOP_T2V, prompt="rain on a window", duration=12.75, resolution="1080p")
    assert text.translate(asked) == {
        "prompt": "rain on a window", "duration": 12.75, "resolution": "1080P", "aspect_ratio": "16:9",
        "prompt_expansion_mode": "balanced",
    }  # fmt: skip
    assert text.price(asked, {}, FAL) == 2.04
    assert text.price({**asked, "resolution": "480p", "duration": 4.25}, {}, FAL) == 0.2125
    still = logical(minimax.LOOP_I2V, prompt="rain", image_url=IMG, enable_prompt_expansion=False)
    body = image.translate(still)
    assert (
        body["image_url"] == IMG
        and body["prompt_expansion_mode"] == "disabled"
        and "aspect_ratio" not in body
    )
    assert image.price(still, {}, FAL) == 0.68
    assert image.price(still, {}, {image.model: 0.0325}) is None  # otra tarifa: no se adivina
    with pytest.raises(ProviderError):
        text.translate({**asked, "duration": 5})


def test_ideogram_layers_have_no_price_before_they_finish():
    route = route_of("fal", ideogram_v46.LAYERS_ID)
    asked = logical(ideogram_v46.LAYERS_ID, image_url=IMG, resolution="2k")
    assert route.translate(asked) == {"image_url": IMG, "resolution": "2K"}
    assert route.price(asked, {}, FAL) is None and "0.94" in route.notes[0]
    layers = [{"type": "image", "image": {"url": f"https://v3b.fal.media/{n}.png", "content_type": "image/png"}}
              for n in range(3)]  # fmt: skip
    found = extract_outputs({"layers": layers, "width": 10, "height": 10, "seed": 1})
    assert [o["kind"] for o in found] == ["image"] * 3
