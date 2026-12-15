"""Kling 4.5 Preview (`store/kling_45.py`): 1080p en Higgsfield o fal.ai, borrador a 480p y su final en Higgsfield.
Sin gastar."""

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
    for resolution, rate in (("480p", 0.049), ("1080p", 0.197)):
        quote = (await http.post("/v1/estimate", json={
            "model": k.TEXT, "input": {"prompt": "x", "duration": 20, "resolution": resolution},
        })).json()  # fmt: skip
        assert [o["provider"] for o in quote["options"]] == ["higgsfield"]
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
    assert route.price(logical, {}, {k.FAL_IMAGE: 0.197}) == 1.97
    assert route.price(logical, {}, {k.FAL_IMAGE: 0.3}) is None  # una tarifa nueva no se adivina
    with pytest.raises(ProviderError):
        route.check({**logical, "resolution": "480p"}, {})
