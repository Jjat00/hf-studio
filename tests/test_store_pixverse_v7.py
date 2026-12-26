"""PixVerse V7 en las tiendas (`store/pixverse_v7.py`): modelo propio, traducción fiel de los tres modos y precio
por segundo con las tablas de tests/fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.pricing import approximate
from hf_studio.providers import ProviderError
from hf_studio.providers.registry import PROVIDERS
from hf_studio.providers.routes import routes_for, with_defaults
from hf_studio.store import pixverse_v7

FIXTURES = Path(__file__).parent / "fixtures"
PRICES = {
    name: json.loads((FIXTURES / f"prices_{name}.json").read_text(encoding="utf-8"))
    for name in ("apimart", "kie")
}
ROUTES = {"apimart": pixverse_v7.apimart(), "kie": pixverse_v7.kie()}
T2V, I2V, R2V = pixverse_v7.T2V, pixverse_v7.I2V, pixverse_v7.R2V
IMG, IMG2, VID, AUD = (f"https://cdn.test/{n}" for n in ("a.png", "b.png", "move.mp4", "beat.wav"))


def logical(model_id: str, **extra) -> dict:
    base = {} if model_id == I2V else {"prompt": "a fox in the snow"}
    return with_defaults(get_catalog().get(model_id)["input_schema"], {**base, **extra})


def body(provider: str, model_id: str, **extra) -> dict:
    data = logical(model_id, **extra)
    return ROUTES[provider][model_id].translate(data, frozenset({"prompt", *extra}))


def price(provider: str, model_id: str, hints: dict | None = None, **extra) -> float | None:
    return ROUTES[provider][model_id].price(logical(model_id, **extra), hints or {}, PRICES[provider])


def test_v7_is_a_store_model_on_both_stores():
    assert not any(m.startswith("pixverse/v7/") for m in PROVIDERS["higgsfield"].routes())
    for model_id in (T2V, I2V, R2V):
        model = get_catalog().get(model_id)
        assert model["store"] is (model_id == R2V) and model["family"] == "pixverse-v7"
        for provider in ("apimart", "kie"):
            assert routes_for(PROVIDERS[provider].routes(), model_id)


def test_text_to_video_bodies():
    assert body("apimart", T2V, aspect_ratio="21:9", resolution="2k", duration=60) == {
        "prompt": "a fox in the snow", "duration": 60, "resolution": "2k", "audio": True, "aspect_ratio": "21:9"}  # fmt: skip
    assert ROUTES["apimart"][T2V].model == "pixverse-v7"
    assert body("kie", T2V, generate_audio=False) == {
        "prompt": "a fox in the snow", "duration": 5, "quality": "720p", "generate_audio_switch": False,
        "aspect_ratio": "16:9"}  # fmt: skip
    assert ROUTES["kie"][T2V].model == "pixverse-v7/text-to-video"
    for provider in ("apimart", "kie"):  # V7 no tiene semilla ni prompt negativo
        with pytest.raises(ProviderError):
            ROUTES[provider][T2V].translate({**logical(T2V), "seed": 7})


def test_image_to_video_bodies():
    am = body("apimart", I2V, image_url=IMG, resolution="1080p")
    assert am == {"image_urls": [IMG], "duration": 5, "resolution": "1080p", "audio": True}
    kie = body("kie", I2V, image_url=IMG, prompt="she turns")
    assert kie == {"image_urls": [IMG], "prompt": "she turns", "duration": 5, "quality": "720p",
                   "generate_audio_switch": True}  # fmt: skip
    assert ROUTES["kie"][I2V].model == "pixverse-v7/image-to-video"
    assert "aspect_ratio" not in get_catalog().get(I2V)["input_schema"]["properties"]


def test_reference_to_video_names_each_reference():
    refs = {"image_urls": [IMG, IMG2], "video_urls": [VID], "audio_urls": [AUD]}
    am = body("apimart", R2V, **refs)
    assert am["image_references"] == [{"url": IMG, "ref_name": "image1"}, {"url": IMG2, "ref_name": "image2"}]
    assert am["video_references"] == [{"url": VID, "ref_name": "video1"}]
    assert am["audio_references"] == [{"url": AUD, "ref_name": "audio1"}]
    assert am["aspect_ratio"] == "auto" and not {"image_urls", "video_urls", "audio_urls"} & set(am)
    kie = body("kie", R2V, **refs)
    assert kie["image_references"][1] == {"image_url": IMG2, "ref_name": "image2"}
    assert kie["video_references"] == [{"video_url": VID, "ref_name": "video1"}]
    assert kie["audio_references"] == [{"audio_url": AUD, "ref_name": "audio1"}]
    assert ROUTES["kie"][R2V].model == "pixverse-v7/reference-to-video"
    only_image = body("kie", R2V, image_urls=[IMG])
    assert "video_references" not in only_image and "audio_references" not in only_image
    for provider in ("apimart", "kie"):  # audio solo no basta
        with pytest.raises(ProviderError) as info:
            body(provider, R2V, audio_urls=[AUD])
        assert info.value.kind == "unsupported"


def test_reference_length_limits():
    data = logical(R2V, video_urls=[VID], audio_urls=[AUD])
    for provider in ("apimart", "kie"):
        check = ROUTES[provider][R2V].check
        check(data, {"input_video_seconds": 30, "input_audio_seconds": 30})
        for hints in ({"input_video_seconds": 31}, {"input_audio_seconds": 30.5}):
            with pytest.raises(ProviderError) as info:
                check(data, hints)
            assert info.value.kind == "unsupported"


def test_prices_per_second_by_resolution():
    # 5 s a 720p: APIMart 0,0568 USD/s y KIE 0,071 USD/s (APIMart ~20 % más barato); con o sin audio igual
    assert price("apimart", T2V) == round(0.0568 * 5, 4) == price("apimart", T2V, generate_audio=False)
    assert price("kie", T2V) == round(0.071 * 5, 4) == price("kie", T2V, generate_audio=False)
    assert price("apimart", T2V) < price("kie", T2V)
    assert price("apimart", I2V, image_url=IMG, resolution="2k", duration=10) == round(0.2136 * 10, 4)
    assert price("kie", I2V, image_url=IMG, resolution="480p", duration=3) == round(0.036 * 3, 4)
    assert price("kie", R2V, image_urls=[IMG], resolution="1080p") == round(0.142 * 5, 4)


def test_reference_videos_add_their_seconds():
    assert price("kie", R2V, video_urls=[VID]) is None  # falta el largo de los videos
    # 5 s de salida + 7,2 s de referencia redondeados a 8 = 13 s
    assert price("kie", R2V, {"input_video_seconds": 7.2}, video_urls=[VID]) == round(0.071 * 13, 4)
    # 7,004 s (medido en milésimas) también sube a 8
    assert price("kie", R2V, {"input_video_seconds": 7.004}, video_urls=[VID]) == round(0.071 * 13, 4)
    # APIMart solo cobra la salida, aunque no se sepa el largo de las referencias
    assert price("apimart", R2V, {"input_video_seconds": 7.2}, video_urls=[VID]) == round(0.0568 * 5, 4)
    assert price("apimart", R2V, video_urls=[VID]) == round(0.0568 * 5, 4)
    assert price("kie", R2V, {"input_video_seconds": 30}, video_urls=[VID], duration=60) == round(
        0.071 * 90, 4
    )


@pytest.mark.parametrize("provider", ["apimart", "kie"])
def test_reference_clips_last_at_least_three_seconds(provider):
    route = ROUTES[provider][R2V]
    one = {**logical(R2V, video_urls=[VID])}
    with pytest.raises(ProviderError):
        route.check(one, {"input_video_seconds": 2})
    with pytest.raises(ProviderError):  # dos videos que suman 5 s: alguno dura menos de 3
        route.check({**one, "video_urls": [VID, VID]}, {"input_video_seconds": 5})
    with pytest.raises(ProviderError):
        route.check({**logical(R2V, image_urls=[IMG], audio_urls=[VID])}, {"input_audio_seconds": 2})
    route.check(one, {"input_video_seconds": 3})


def test_higgsfield_sells_text_and_image_to_video():
    routes = pixverse_v7.higgsfield()
    assert {mid: r.model for mid, r in routes.items()} == {T2V: T2V, I2V: I2V}
    assert routes[T2V].translate(logical(T2V, resolution="2k", duration=60)) == {
        "prompt": "a fox in the snow", "duration": 60, "resolution": "2K", "aspect_ratio": "16:9", "generate_audio": True,
    }  # fmt: skip
    with pytest.raises(ProviderError, match="needs a prompt"):
        routes[I2V].translate(logical(I2V, image_url=IMG))
    text = (
        "Rates per second of output video are $0.078125 at 480p, $0.15625 at 720p, $0.296875 at 1080p and $0.53125 at "
        "2K. Audio is included. A five-second video at 720p costs $0.78125 before customer discounts."
    )
    assert approximate(text, {"duration": 10, "resolution": "2k"}, {})["usd"] == pytest.approx(5.3125)
    assert approximate(text, {"duration": 5}, {})["usd"] == pytest.approx(0.78125)
