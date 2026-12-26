"""Kling 4.5 Preview (`store/kling_45.py`): 1080p en Higgsfield, fal.ai, APIMart o KIE, borrador a 480p y su final en
Higgsfield o KIE, y referencias. Sin gastar."""

from __future__ import annotations

import pytest
from sqlalchemy import update

from hf_studio.db import Job, utcnow
from hf_studio.providers import ProviderError
from hf_studio.store import kling_45 as k
from tests.test_routing import env, tick  # noqa: F401  (fixture)

RATES = (
    "Rates in USD per video second: 480p draft: $0.049; 1080p: $0.197. Total price = selected rate × output "
    "duration in seconds.\n\nA draft and its finalization are billed separately."
)


async def higgsfield_draft(app, http, fakes, **extra) -> dict:
    fakes.hf_formula = RATES
    job = (await http.post("/v1/generations", json={
        "model": k.TEXT, "input": {"prompt": "a fox", "duration": 12, "resolution": "480p", **extra}, "max_usd": 5,
    })).json()  # fmt: skip
    await tick(app)
    async with app.state.sessions() as s:  # Higgsfield simulado no termina: se da por terminado
        await s.execute(
            update(Job)
            .where(Job.id == job["id"])
            .values(status="completed", finished_at=utcnow(), hf_request_id="hf-draft")
        )
        await s.commit()
    return job


async def test_higgsfield_quotes_the_draft_and_the_1080p_rate(env):  # noqa: F811
    _, http, fakes = env
    fakes.hf_formula = RATES
    for resolution, rate, providers in (
        ("480p", 0.049, ["higgsfield", "kie"]),
        ("1080p", 0.197, ["higgsfield", "apimart", "kie"]),
    ):
        quote = (await http.post("/v1/estimate", json={
            "model": k.TEXT, "input": {"prompt": "x", "duration": 20, "resolution": resolution},
        })).json()  # fmt: skip
        assert [o["provider"] for o in quote["options"]] == providers
        assert quote["usd"] == pytest.approx(20 * rate)


async def test_a_480p_draft_is_finished_on_higgsfield(env):  # noqa: F811
    app, http, fakes = env
    job = await higgsfield_draft(app, http, fakes)
    assert fakes.sent["higgsfield"][0] == {"prompt": "a fox", "duration": 12, "resolution": "480p"}  # fmt: skip
    quote = (
        await http.post(
            "/v1/estimate", json={"model": k.FINAL_ID, "input": {"draft_generation_id": job["id"]}}
        )
    ).json()
    assert [o["provider"] for o in quote["options"]] == ["higgsfield"]
    assert quote["kind"] == "approx" and quote["usd"] == round(12 * 0.197, 4)
    await http.post("/v1/generations", json={
        "model": k.FINAL_ID, "input": {"draft_generation_id": job["id"]}, "max_usd": quote["usd"],
    })  # fmt: skip
    await tick(app)
    assert fakes.sent["higgsfield"][-1] == {"draft_id": "hf-draft"}


async def test_only_kling_45_drafts_can_be_finished(env):  # noqa: F811
    app, http, fakes = env

    async def code(model: str, generation_id: str) -> str:
        r = await http.post(
            "/v1/estimate", json={"model": model, "input": {"draft_generation_id": generation_id}}
        )
        return r.json()["error"]["code"]

    draft = await higgsfield_draft(app, http, fakes)
    # Un borrador de Kling no sirve para el final de Seedance 2.5, ni al revés.
    assert await code("bytedance/seedance-2.5-draft/final", draft["id"]) == "not_a_draft"
    full = (await http.post("/v1/generations", json={
        "model": k.TEXT, "input": {"prompt": "x", "resolution": "1080p"}, "max_usd": 5,
    })).json()  # fmt: skip
    async with app.state.sessions() as s:
        await s.execute(
            update(Job).where(Job.id == full["id"]).values(status="completed", finished_at=utcnow())
        )
        await s.commit()
    assert await code(k.FINAL_ID, full["id"]) == "not_a_draft"
    assert await code(k.FINAL_ID, "nope") == "draft_not_found"


def test_fal_makes_only_the_1080p_version():
    route = k.fal()[k.IMAGE]
    logical = {"image_url": "https://cdn.test/a.png", "prompt": "x", "duration": 10, "resolution": "1080p"}
    assert route.translate(logical, frozenset(logical)) == {
        "start_image_url": "https://cdn.test/a.png", "prompt": "x", "duration": 10, "resolution": "1080p",
    }  # fmt: skip
    route.check(logical, {})
    assert route.price(logical, {}, {k.FAL_IMAGE: 0.246}) == 2.46
    assert route.price(logical, {}, {k.FAL_IMAGE: 0.3}) is None  # una tarifa nueva no se adivina
    with pytest.raises(ProviderError):
        route.check({**logical, "resolution": "480p"}, {})


def test_apimart_makes_only_the_1080p_version():
    routes = k.apimart()
    prices = {"kling-v4.5-preview|1080P": 0.1985296, "kling-v4.5-preview|480P": 0.0529416}
    text = {"prompt": "x", "duration": 20, "resolution": "1080p", "aspect_ratio": "9:16"}
    assert routes[k.TEXT].model == "kling-v4.5-preview"
    assert routes[k.TEXT].translate(text, frozenset(text)) == text
    assert routes[k.TEXT].price(text, {}, prices) == round(20 * 0.1985296, 4)
    image = {"image_url": "https://cdn.test/a.png", "end_image_url": "https://cdn.test/b.png", "prompt": "x",
             "resolution": "1080p"}  # fmt: skip
    assert routes[k.IMAGE].translate(image, frozenset(image)) == {
        "first_frame_image": "https://cdn.test/a.png", "last_frame_image": "https://cdn.test/b.png", "prompt": "x",
        "resolution": "1080p", "duration": 10,  # siempre: APIMart haría 5 s por defecto
    }  # fmt: skip
    routes[k.IMAGE].check(image, {})
    for bad in ({**image, "resolution": "480p"}, {f: v for f, v in image.items() if f != "prompt"}):
        with pytest.raises(ProviderError):  # su 480p no se termina; y pide prompt también con imagen
            routes[k.IMAGE].check(bad, {})
    with pytest.raises(ProviderError):  # aspect_ratio solo en texto a video
        routes[k.IMAGE].translate({**image, "aspect_ratio": "1:1"}, frozenset({"aspect_ratio"}))


async def test_higgsfield_is_the_cheapest_at_1080p(env):  # noqa: F811
    _, http, fakes = env
    fakes.hf_formula = RATES
    quote = (await http.post("/v1/estimate", json={
        "model": k.TEXT, "input": {"prompt": "x", "duration": 10, "resolution": "1080p"},
    })).json()  # fmt: skip
    # Por segundo: Higgsfield 0,197, APIMart 0,1985 y KIE 0,221.
    assert [(o["provider"], o["usd"]) for o in quote["options"]] == [
        ("higgsfield", 1.97),
        ("apimart", 1.9853),
        ("kie", 2.21),
    ]
    draft = (await http.post("/v1/estimate", json={
        "model": k.TEXT, "input": {"prompt": "x", "duration": 10, "resolution": "480p"},
    })).json()  # fmt: skip
    assert [(o["provider"], o["usd"]) for o in draft["options"]] == [("higgsfield", 0.49), ("kie", 0.59)]


def test_kie_makes_1080p_and_drafts():
    routes = k.kie()
    prices = {
        "kling 4.5 preview, text-to-video, 1080p": 0.221,
        "kling 4.5 preview, image-to-video, 1080p": 0.221,
        "kling 4.5 preview, image-to-video, 480p": 0.059,
    }
    text = {"prompt": "x", "duration": 20, "resolution": "1080p", "aspect_ratio": "9:16"}
    assert routes[k.TEXT].model == "kling-4.5-preview/text-to-video"
    assert routes[k.TEXT].translate(text, frozenset(text)) == text
    assert routes[k.TEXT].price(text, {}, prices) == round(20 * 0.221, 4)
    image = {
        "image_url": "https://cdn.test/a.png",
        "end_image_url": "https://cdn.test/b.png",
        "resolution": "1080p",
    }
    assert routes[k.IMAGE].translate(image, frozenset(image)) == {
        "first_frame_url": "https://cdn.test/a.png", "last_frame_url": "https://cdn.test/b.png",
        "resolution": "1080p", "duration": 10,  # siempre: sin ella KIE cobra lo que dure el video
    }  # fmt: skip
    draft = {**image, "resolution": "480p"}
    assert (
        routes[k.IMAGE].translate(draft, frozenset(draft))["draft"] is True
    )  # sin esto no se podría terminar
    assert routes[k.IMAGE].price(draft, {}, prices) == 0.59
    with pytest.raises(ProviderError, match="20,000"):
        routes[k.TEXT].translate({**text, "prompt": "x" * 20001})


def test_references():
    asked = {"prompt": "@Image1 rides @image2 by @image_3", "image_urls": ["https://cdn.test/a.png"] * 3,
             "duration": 12, "resolution": "1080p", "aspect_ratio": "9:16"}  # fmt: skip
    kie, fal = k.kie()[k.REFERENCE], k.fal()[k.REFERENCE]
    assert (kie.model, fal.model) == (k.KIE_REFERENCE, k.FAL_REFERENCE)
    # KIE solo entiende @image_N; fal admite las dos formas.
    assert kie.translate(asked) == {**asked, "prompt": "@image_1 rides @image_2 by @image_3"}
    assert fal.translate(asked) == asked
    draft = {**asked, "resolution": "480p"}
    assert kie.translate(draft)["draft"] is True
    with pytest.raises(ProviderError, match="add @Image2"):  # un borrador debe citar todas
        kie.translate({**draft, "prompt": "@Image1 walks"})
    assert kie.price(asked, {}, {"kling 4.5 preview, reference-to-video, 1080p": 0.221}) == 2.652


async def test_a_kie_draft_is_finished_on_kie(env):  # noqa: F811
    app, http, fakes = env
    job = (await http.post("/v1/generations", json={
        "model": k.REFERENCE, "max_usd": 5,
        "input": {"prompt": "@Image1 walks", "image_urls": ["https://cdn.test/a.png"], "duration": 12,
                  "resolution": "480p"},
    })).json()  # fmt: skip
    await tick(app)
    assert fakes.sent["kie"][0]["input"]["draft"] is True
    async with app.state.sessions() as s:
        await s.execute(
            update(Job)
            .where(Job.id == job["id"])
            .values(status="completed", finished_at=utcnow(), hf_request_id="kie-draft")
        )
        await s.commit()
    asked = {"model": k.FINAL_ID, "input": {"draft_generation_id": job["id"]}}
    quote = (await http.post("/v1/estimate", json=asked)).json()
    assert [(o["provider"], o["model"], o["usd"]) for o in quote["options"]] == [
        ("kie", k.KIE_FINAL, round(12 * 0.221, 4)),
    ]
    await http.post("/v1/generations", json={**asked, "max_usd": quote["usd"]})
    await tick(app)
    assert fakes.sent["kie"][-1]["model"] == k.KIE_FINAL
    assert fakes.sent["kie"][-1]["input"] == {"draft_task_id": "kie-draft"}
