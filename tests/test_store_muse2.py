"""Muse Image 2 y Muse Video 2 de Meta en APIMart, KIE, Higgsfield y fal.ai (`store/muse2.py`). Sin gastar créditos."""

from __future__ import annotations

import pytest

from hf_studio import store
from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.apimart import APIMartProvider
from hf_studio.providers.routes import with_defaults
from hf_studio.store import muse2 as m
from tests.test_routes import _prices, route_of, sample
from tests.test_routing import env, tick  # noqa: F401  (fixture)

IMG, VID = "https://cdn.test/a.png", "https://cdn.test/a.mp4"
APIMART, FAL = _prices("apimart"), _prices("fal")


def body(provider: str, model_id: str, **extra) -> dict:
    return route_of(provider, model_id).translate({**sample(model_id), **extra})


def refused(provider: str, model_id: str, **extra) -> None:
    with pytest.raises(ProviderError) as info:
        body(provider, model_id, **extra)
    assert info.value.kind == "unsupported"


def test_models_routes_and_old_ids():
    ids = {x["id"] for x in m.MODELS}
    assert ids == {m.T2I, m.EDIT, m.T2V, m.I2V, m.R2V, m.V2V, m.CONTINUE}
    assert set(m.apimart()) == {m.T2I, m.EDIT, m.T2V, m.I2V, m.R2V}
    assert set(m.fal()) == ids
    # Ni KIE ni Higgsfield tienen un primer fotograma exacto.
    assert set(m.kie()) == set(m.higgsfield()) == ids - {m.I2V}
    assert [i for i in ids if store.models()[i]["store"]] == [m.I2V]  # el único que Higgsfield no vende
    assert APIMartProvider._submit_path("muse-image-2-ext") == "/v1/images/generations"
    assert APIMartProvider._submit_path("muse-video-2-ext") == "/v1/videos/generations"
    # Los ids de Muse 1 (APIMart los sirve ya con Muse 2) siguen funcionando
    assert get_catalog().get("muse/muse-image/edit")["id"] == m.EDIT
    assert get_catalog().get("muse/muse-video/reference-to-video")["id"] == m.R2V


def test_image_bodies_and_prices():
    assert body("apimart", m.T2I, prompt="a fox") == {
        "prompt": "a fox",
        "aspect_ratio": "1:1",
        "resolution": "1K",
        "n": 1,
    }
    assert route_of("apimart", m.T2I).price(sample(m.T2I), {}, APIMART) == 0.0048
    assert route_of("apimart", m.T2I).price({**sample(m.T2I), "resolution": "2K"}, {}, APIMART) == 0.0072
    out = body("apimart", m.EDIT)
    assert "aspect_ratio" not in out and out["image_urls"]  # auto sigue a las referencias
    refused("apimart", m.T2I, num_images=2)  # APIMart hace una por tarea: varias van a fal.ai
    assert body("fal", m.T2I, num_images=3)["num_images"] == 3
    assert route_of("fal", m.T2I).price({**sample(m.T2I), "num_images": 3}, {}, FAL) == 0.03
    refused("fal", m.T2I, resolution="2K")


def test_video_bodies():
    assert body("apimart", m.T2V, prompt="waves") == {
        "prompt": "waves", "duration": 5, "aspect_ratio": "16:9", "resolution": "720p", "n": 1,
    }  # fmt: skip
    i2v = body("apimart", m.I2V, image_url=IMG)
    assert i2v["image_urls"] == [IMG] and i2v["generation_type"] == "frame" and "image_url" not in i2v
    assert body("apimart", m.R2V, image_urls=[IMG])["generation_type"] == "reference"
    refused("apimart", m.R2V, image_urls=[IMG], audio_urls=["https://cdn.test/a.mp3"])
    fal_r2v = body("fal", m.R2V, image_urls=[IMG], audio_urls=["https://cdn.test/a.mp3"])
    assert fal_r2v["reference_image_urls"] == [IMG] and fal_r2v["reference_audio_urls"]
    assert body("fal", m.V2V, video_urls=[VID])["video_urls"] == [VID]
    assert "aspect_ratio" not in body("fal", m.CONTINUE, video_url=VID)


def test_video_prices():
    apimart = route_of("apimart", m.T2V)
    assert apimart.price({**sample(m.T2V), "duration": 10}, {}, APIMART) == 0.12  # 0,012 USD/s
    fal = route_of("fal", m.T2V)
    assert fal.price({**sample(m.T2V), "duration": 10}, {}, FAL) == 0.8  # 0,08 USD/s publicado
    v2v = route_of("fal", m.V2V)
    logical = {**sample(m.V2V), "duration": 5}
    assert v2v.price(logical, {}, FAL) is None  # falta la duración del video de entrada
    assert v2v.price(logical, {"input_video_seconds": 5}, FAL) == 0.8
    cont = route_of("fal", m.CONTINUE)
    assert (
        cont.price({**sample(m.CONTINUE), "duration": 5}, {"input_video_seconds": 60}, FAL) == 2.8
    )  # 30 + 5 s
    assert fal.price(sample(m.T2V), {}, {}) is None  # sin precio de fal para el endpoint


def test_kie_video():
    kie, text = _prices("kie"), route_of("kie", m.T2V)
    assert body("kie", m.T2V, prompt="waves") == {
        "prompt": "waves", "duration": 5, "ratio": "16:9", "resolution": "720p",
    }  # fmt: skip
    assert text.price({**sample(m.T2V), "duration": 10}, {}, kie) == 0.3  # 0,03 USD por segundo generado
    assert body("kie", m.R2V, image_urls=[IMG])["reference_images"] == [IMG]
    v2v = route_of("kie", m.V2V)
    assert body("kie", m.V2V, video_urls=[VID], aspect_ratio="16:9")["reference_videos"] == [VID]
    assert v2v.price({**sample(m.V2V), "duration": 5}, {"input_video_seconds": 20}, kie) == 0.15
    assert body("kie", m.CONTINUE, video_url=VID, aspect_ratio="9:16")["previous_video"] == VID
    for mid in (m.V2V, m.CONTINUE):  # «auto» sigue al video en fal; en KIE, al prompt
        refused("kie", mid, aspect_ratio="auto")
    refused("kie", m.T2V, prompt="x" * 32001)
    v2v.check({}, {"input_video_seconds": 30})
    with pytest.raises(ProviderError):
        v2v.check({}, {"input_video_seconds": 31})


def test_warns_when_the_uploaded_references_weigh_more_than_11_mb():
    for mid in m.apimart():
        route = route_of("apimart", mid)
        route.check(sample(mid), {"input_image_bytes": 11 * 1024 * 1024})
        with pytest.raises(ProviderError, match="11 MB"):
            route.check(sample(mid), {"input_image_bytes": 28 * 1024 * 1024})


def _translate(routes: dict, mid: str, **extra) -> dict:
    asked = {"prompt": "a fox", **extra}
    return routes[mid].translate(
        with_defaults(get_catalog().get(mid)["input_schema"], asked), frozenset(asked)
    )


def test_kie_images():
    routes = m.kie()
    images = ["https://cdn.test/a.png"]
    assert _translate(routes, m.EDIT, image_urls=images, resolution="2K") == {
        "prompt": "a fox", "images": images, "aspect_ratio": "auto", "resolution": "2K",
    }  # fmt: skip
    assert routes[m.T2I].price({"resolution": "2K"}, {}, _prices("kie")) == 0.005
    with pytest.raises(ProviderError, match="one Muse image"):  # sin campo `n`: 422
        _translate(routes, m.T2I, num_images=2)


def test_higgsfield_ids_and_bodies():
    routes = m.higgsfield()
    videos = ["https://cdn.test/a.mp4"]
    assert routes[m.T2I].model == "meta/muse-image-2.0/text-to-image"
    assert _translate(routes, m.T2I, resolution="2K") == {
        "prompt": "a fox",
        "aspect_ratio": "1:1",
        "resolution": "2k",
    }
    assert routes[m.V2V].model == "meta/muse-video-2.0/reference-to-video"
    assert _translate(routes, m.V2V, video_urls=videos, aspect_ratio="9:16") == {
        "prompt": "a fox", "duration": 5, "video_urls": videos, "aspect_ratio": "9:16", "resolution": "720p",
    }  # fmt: skip
    with pytest.raises(ProviderError):  # Higgsfield no acepta «auto»
        _translate(routes, m.V2V, video_urls=videos)
    # Al continuar, la salida siempre sigue al video de origen.
    assert _translate(routes, m.CONTINUE, video_url=videos[0]) == {
        "prompt": "a fox", "duration": 5, "video_url": videos[0], "resolution": "720p",
    }  # fmt: skip
    with pytest.raises(ProviderError):
        _translate(routes, m.CONTINUE, video_url=videos[0], aspect_ratio="1:1")
    with pytest.raises(ProviderError):
        routes[m.CONTINUE].check({}, {"input_video_seconds": 31})


async def test_higgsfield_wins_when_continuing_with_auto(env):  # noqa: F811
    app, http, fakes = env
    fakes.hf_usd = "0.200"
    asked = {"prompt": "x", "video_url": "https://cdn.test/a.mp4"}
    quote = (await http.post("/v1/estimate", json={
        "model": m.CONTINUE, "input": asked, "hints": {"input_video_seconds": 10},
    })).json()  # fmt: skip
    assert (quote["provider"], quote["usd"], quote["options"][0]["model"]) == (
        "higgsfield", 0.2, "meta/muse-video-2.0/extend",
    )  # fmt: skip
    await http.post("/v1/generations", json={"model": m.CONTINUE, "input": asked, "max_usd": 1,
                                             "hints": {"input_video_seconds": 10}})  # fmt: skip
    await tick(app)
    assert fakes.sent["higgsfield"] == [{**asked, "duration": 5, "resolution": "720p"}]
