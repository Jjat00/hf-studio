"""HY Image 3.5 por APIMart: modos de edición, transparencia y su precio."""

from __future__ import annotations

import pytest

from hf_studio import store
from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.routes import with_defaults
from hf_studio.store.hunyuan_image_35 import EDIT, NAME, T2I, apimart
from tests.test_routes import _prices

IMG = "https://cdn.test/a.png"


def run(model_id: str, **extra) -> tuple[dict, float | None]:
    logical = with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a fox", **extra})
    route = apimart()[model_id]
    return route.translate(logical), route.price(logical, {}, _prices("apimart"))


def test_text_to_image_and_transparency():
    body, usd = run(T2I, resolution="4k", aspect_ratio="16:9")
    assert body == {"prompt": "a fox", "resolution": "4K", "size": "16:9", "n": 1}
    assert usd == 0.043
    body, usd = run(T2I, background="transparent")
    assert body["generation_mode"] == "transparent_normal" and "background" not in body
    assert usd == 0.036
    assert NAME in store.apimart_image_models()


def test_edit_modes():
    body, usd = run(EDIT, image_urls=[IMG])
    assert body["size"] == "auto" and "generation_mode" not in body and usd == 0.024
    assert run(EDIT, image_urls=[IMG], edit_mode="local")[0]["generation_mode"] == "single_local_edit"
    body, usd = run(EDIT, image_urls=[IMG], edit_mode="extract", resolution="2k")
    assert body["generation_mode"] == "transparent_local_edit" and usd == 0.048
    with pytest.raises(ProviderError):
        run(EDIT, image_urls=[IMG], edit_mode="global", background="transparent")
