"""Seedream (ByteDance) en APIMart y KIE: cuerpos traducidos, precios y casos sin equivalente. Sin gastar créditos."""

from __future__ import annotations

import json

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.apimart import APIMartProvider
from hf_studio.providers.registry import PROVIDERS
from hf_studio.providers.routes import routes_for, with_defaults
from hf_studio.store import seedream
from tests.test_routes import FIXTURES
from tests.test_routing import env  # noqa: F401  (fixture)

PRICES = {
    p: json.loads((FIXTURES / f"prices_{p}.json").read_text(encoding="utf-8")) for p in ("apimart", "kie")
}
SCHEMAS = {m["id"]: m["input_schema"] for m in seedream.MODELS}
PRO = "bytedance/seedream/v5.0/pro"  # Seedream 5.0 Pro: modelo de Higgsfield con rutas de tienda
SCHEMAS.update(
    {f"{PRO}/{m}": get_catalog().get(f"{PRO}/{m}")["input_schema"] for m in ("text-to-image", "edit")}
)
IMG = ["https://cdn.test/a.png", "https://cdn.test/b.png"]


def run(provider: str, model_id: str, **fields):
    """(modelo en el proveedor, cuerpo traducido, precio) de una entrada con los valores por defecto."""
    (route,) = routes_for(PROVIDERS[provider].routes(), model_id)
    logical = with_defaults(SCHEMAS[model_id], {"prompt": "a fox", **fields})
    return (
        route.model,
        route.translate(logical, frozenset({"prompt", *fields})),
        route.price(logical, {}, PRICES[provider]),
    )


def unsupported(provider: str, model_id: str, **fields) -> None:
    with pytest.raises(ProviderError) as info:
        run(provider, model_id, **fields)
    assert info.value.kind == "unsupported"


def test_every_version_and_mode_is_listed():
    assert sorted(m["id"] for m in seedream.MODELS) == sorted(
        [f"bytedance/seedream-{v}/{m}" for v in ("4.0", "4.5", "5.0-lite", "5.0-flash", "5.5")
         for m in ("text-to-image", "edit")]
        + ["bytedance/seedream-3.0/text-to-image", "bytedance/seedream-5.5/layer-decomposition"]
    )  # fmt: skip
    assert seedream.APIMART_IMAGE_MODELS == {
        "seedream-4-0", "seedream-4-5", "seedream-5-0-lite", "seedream-5-0-flash", "seedream-5-0-pro",
        "seedream-5-5",
    }  # fmt: skip
    for model in seedream.APIMART_IMAGE_MODELS:
        assert APIMartProvider._submit_path(model) == "/v1/images/generations"


def test_seedream_3_runs_on_kie_only_with_its_size_presets():
    mid = "bytedance/seedream-3.0/text-to-image"
    assert not routes_for(PROVIDERS["apimart"].routes(), mid)
    assert run("kie", mid, aspect_ratio="9:16", seed=7) == (
        "bytedance/seedream",
        {"prompt": "a fox", "image_size": "portrait_16_9", "guidance_scale": 2.5, "seed": 7},
        0.0175,
    )


def test_seedream_4_on_both_stores():
    mid = "bytedance/seedream-4.0/edit"
    assert run("apimart", mid, image_urls=IMG, aspect_ratio="16:9", resolution="4k") == (
        "seedream-4-0",
        {"prompt": "a fox", "size": "16:9", "resolution": "4K", "image_urls": IMG},
        0.0195,
    )
    assert run("kie", mid, image_urls=IMG, aspect_ratio="2:3") == (
        "bytedance/seedream-v4-edit",
        {"prompt": "a fox", "image_size": "portrait_3_2", "image_resolution": "2K", "image_urls": IMG},
        0.025,
    )
    t2i = "bytedance/seedream-4.0/text-to-image"
    assert run("kie", t2i)[2] == 0.025
    # La semilla y los prompts largos solo los toma KIE; 2:1 y más de 10 imágenes solo APIMart.
    unsupported("apimart", t2i, seed=3)
    unsupported("apimart", t2i, prompt="x" * 1001)
    unsupported("kie", t2i, aspect_ratio="2:1")
    unsupported("kie", mid, image_urls=[f"https://cdn.test/{n}.png" for n in range(11)])
    unsupported("kie", mid, image_urls=IMG, aspect_ratio="auto")


def test_seedream_4_5_and_lite_map_resolution_to_kie_quality():
    assert run("kie", "bytedance/seedream-4.5/text-to-image", resolution="4k") == (
        "seedream/4.5-text-to-image", {"prompt": "a fox", "aspect_ratio": "1:1", "quality": "high"}, 0.0325
    )  # fmt: skip
    assert run("kie", "bytedance/seedream-5.0-lite/edit", image_urls=IMG, resolution="3k") == (
        "seedream/5-lite-image-to-image",
        {
            "prompt": "a fox",
            "aspect_ratio": "1:1",
            "quality": "high",
            "output_format": "jpeg",
            "image_urls": IMG,
        },
        0.0275,
    )
    assert run("apimart", "bytedance/seedream-5.0-lite/text-to-image", output_format="png") == (
        "seedream-5-0-lite",
        {"prompt": "a fox", "size": "1:1", "resolution": "2K", "output_format": "png"},
        0.028,
    )
    unsupported("apimart", "bytedance/seedream-5.0-lite/text-to-image", aspect_ratio="9:21")


def test_seedream_5_pro_is_higgsfields_model_with_store_routes():
    """Higgsfield lo vende desde 2026-11-19: su id es el lógico, las tiendas son rutas y el id viejo es un alias."""
    from hf_studio.catalog import ALIASES

    for mode in ("text-to-image", "edit"):
        mid = f"{PRO}/{mode}"
        assert not get_catalog().get(mid).get("store")
        assert ALIASES[seedream.store_id("5.0-pro", mode)] == mid
        assert get_catalog().get(seedream.store_id("5.0-pro", mode))["id"] == mid
        for provider in ("apimart", "kie"):
            assert routes_for(PROVIDERS[provider].routes(), mid)
    # auto en texto a imagen solo lo hace Higgsfield
    unsupported("apimart", f"{PRO}/text-to-image", aspect_ratio="auto")
    unsupported("kie", f"{PRO}/text-to-image", aspect_ratio="auto")


def test_seedream_5_pro_prices_by_tier_and_extra_references():
    mid = f"{PRO}/edit"
    _, body, usd = run("kie", mid, image_urls=IMG, resolution="2k")
    assert body == {"prompt": "a fox", "aspect_ratio": "1:1", "quality": "high", "image_urls": IMG}
    assert usd == round(0.07 + 0.0025, 4)  # la segunda referencia tiene recargo
    assert run("apimart", mid, image_urls=IMG[:1], resolution="1.5k")[1:] == (
        {"prompt": "a fox", "size": "1:1", "resolution": "1.5K", "image_urls": IMG[:1]},
        0.036,  # 1.5K cuesta como 1K
    )
    assert run("apimart", mid, image_urls=IMG[:1], resolution="2k")[2] == 0.072
    assert run("apimart", mid, image_urls=IMG)[2] is None  # recargo por referencia sin importe publicado
    unsupported("kie", mid, image_urls=IMG, resolution="1.5k")


def test_seedream_5_flash_sends_kie_size():
    assert run(
        "kie", "bytedance/seedream-5.0-flash/text-to-image", resolution="1.5k", aspect_ratio="21:9"
    ) == (
        "seedream/5-flash-text-to-image",
        {"prompt": "a fox", "aspect_ratio": "21:9", "size": "1.5K", "output_format": "jpeg"},
        0.0162,
    )
    assert run("apimart", "bytedance/seedream-5.0-flash/edit", image_urls=IMG[:1], aspect_ratio="auto")[
        1:
    ] == (
        {
            "prompt": "a fox",
            "size": "auto",
            "resolution": "1K",
            "output_format": "jpeg",
            "image_urls": IMG[:1],
        },
        0.0144,
    )
    unsupported("apimart", "bytedance/seedream-5.0-flash/text-to-image", aspect_ratio="auto")


def test_apimart_reference_surcharge_leaves_the_price_unknown():
    from hf_studio.store.seedream import apimart
    from tests.test_routes import _prices

    prices = _prices("apimart")
    for mid in (f"{PRO}/edit", "bytedance/seedream-5.0-flash/edit"):
        route = apimart()[mid]
        one = {"prompt": "p", "image_urls": ["https://cdn.test/a.png"]}
        two = {**one, "image_urls": ["https://cdn.test/a.png", "https://cdn.test/b.png"]}
        assert route.price(one, {}, prices) is not None
        assert route.price(two, {}, prices) is None


def test_seedream_5_5_text_to_image_on_both_stores():
    mid = "bytedance/seedream-5.5/text-to-image"
    assert run("apimart", mid, aspect_ratio="2:1", resolution="1.5k", background="transparent") == (
        "seedream-5-5",
        {"prompt": "a fox", "size": "2:1", "resolution": "1.5K", "output_format": "png",
         "background": "transparent"},
        0.016,  # 1.5K cuesta como 1K
    )  # fmt: skip
    assert run("apimart", mid)[2] == 0.028  # 2K por defecto
    assert run("kie", mid, aspect_ratio="21:9", resolution="1k") == (
        "seedream/5-5-text-to-image",
        {
            "prompt": "a fox",
            "aspect_ratio": "21:9",
            "size": "1K",
            "output_format": "png",
            "background": "auto",
        },
        0.018,
    )
    assert run("kie", mid)[2] == 0.0315
    assert run("kie", mid, resolution="3k")[1]["size"] == "3K"  # 3K solo en KIE (2026-11-28)
    assert run("kie", mid, resolution="3k")[2] == 0.071
    unsupported("apimart", mid, resolution="3k")
    unsupported("kie", mid, aspect_ratio="2:1")  # 2:1 y 1:2 solo en APIMart
    unsupported("kie", mid, prompt="fox")  # KIE pide 5 caracteres o más
    unsupported("apimart", mid, background="transparent", output_format="jpeg")
    unsupported("kie", mid, background="transparent", output_format="jpeg")


def test_seedream_5_5_edit_at_3k_needs_a_fixed_ratio_on_kie():
    mid = "bytedance/seedream-5.5/edit"
    _, body, usd = run("kie", mid, image_urls=IMG, aspect_ratio="16:9", resolution="3k")
    assert body["size"] == "3K" and body["aspect_ratio"] == "16:9" and usd is not None
    unsupported("kie", mid, image_urls=IMG, aspect_ratio="auto", resolution="3k")
    assert run("kie", mid, image_urls=IMG, aspect_ratio="auto", resolution="2k")[1]["aspect_ratio"] == "auto"
    unsupported("apimart", mid, image_urls=IMG, aspect_ratio="16:9", resolution="3k")


def test_seedream_5_5_at_4k_sends_exact_pixels_on_apimart_only():
    mid = "bytedance/seedream-5.5/text-to-image"
    _, body, usd = run("apimart", mid, aspect_ratio="16:9", resolution="4k")
    assert body["size"] == "3840x2160" and "resolution" not in body and usd == 0.0632
    assert run("apimart", mid, aspect_ratio="21:9", resolution="4k")[1]["size"] == "4368x1872"
    unsupported("kie", mid, aspect_ratio="16:9", resolution="4k")  # KIE llega a 3K
    edit = "bytedance/seedream-5.5/edit"
    _, body, usd = run("apimart", edit, image_urls=IMG, aspect_ratio="1:1", resolution="4k")
    assert body["size"] == "2880x2880" and usd is None  # cobra cada imagen de entrada sin publicar el importe
    unsupported("apimart", edit, image_urls=IMG, aspect_ratio="auto", resolution="4k")


def test_seedream_5_5_edit_charges_every_input_image():
    mid = "bytedance/seedream-5.5/edit"
    _, body, usd = run("kie", mid, image_urls=IMG, aspect_ratio="auto")
    assert body == {"prompt": "a fox", "aspect_ratio": "auto", "size": "2K", "output_format": "png",
                    "background": "auto", "image_urls": IMG}  # fmt: skip
    assert usd == round(0.0315 + 2 * 0.0072, 4)  # cada imagen de entrada, la primera también
    assert run("kie", mid, image_urls=IMG[:1], resolution="1.5k")[2] == round(0.018 + 0.0072, 4)
    unsupported("kie", mid, image_urls=[f"https://cdn.test/{n}.png" for n in range(11)])
    # APIMart cobra cada imagen de entrada sin publicar el importe: precio desconocido. `size: auto` es siempre 2K,
    # así que auto va como el nivel solo.
    route = routes_for(PROVIDERS["apimart"].routes(), mid)[0]
    assert route.notes
    _, body, usd = run("apimart", mid, image_urls=IMG[:1], aspect_ratio="auto", resolution="1k")
    assert body == {"prompt": "a fox", "size": "1K", "output_format": "png", "background": "auto",
                    "image_urls": IMG[:1]}  # fmt: skip
    assert usd is None
    assert run("apimart", mid, image_urls=IMG, aspect_ratio="2:1")[1]["size"] == "2:1"  # 2:1 solo en APIMart
    unsupported("kie", mid, image_urls=IMG, aspect_ratio="2:1")
    unsupported("apimart", mid, image_urls=IMG, aspect_ratio="9:21")


def test_seedream_5_5_layer_decomposition_has_an_unknown_price():
    mid = "bytedance/seedream-5.5/layer-decomposition"
    pic = "https://cdn.test/poster.png"
    assert SCHEMAS[mid]["required"] == ["image_url"]
    assert run("kie", mid, image_url=pic, prompt="", resolution="1.5k", max_images=10) == (
        "seedream/5-5-layer-decomposition",
        {"image_url": pic, "size": "1.5K", "max_images": 10, "output_format": "png"},
        None,
    )
    model_id, body, usd = run("apimart", mid, image_url=pic, prompt="split the title")
    assert (model_id, usd) == ("seedream-5-5", None)
    assert body == {"prompt": "split the title", "size": "auto", "output_format": "png",
                    "layer_decomposition": True, "image_urls": [pic],
                    "layer_decomposition_options": {"max_images": 30}}  # fmt: skip
    for provider in ("apimart", "kie"):
        assert routes_for(PROVIDERS[provider].routes(), mid)[0].notes
    unsupported("kie", mid, image_url=pic, resolution="4k")


async def test_layer_outputs_keep_the_base_and_every_layer():
    from hf_studio.providers.apimart import extract_outputs as apimart_outputs
    from hf_studio.providers.kie import extract_outputs as kie_outputs

    urls = ["https://cdn.test/base.png", "https://cdn.test/l1.png", "https://cdn.test/l2.png"]
    assert [o["url"] for o in kie_outputs({"resultJson": json.dumps({"resultUrls": urls})})] == urls
    assert [
        o["url"] for o in apimart_outputs({"images": [{"url": urls, "layer_decomposition": True}]})
    ] == urls


def test_old_seedream_5_pro_requests_still_run_on_the_stores():
    """Un pedido guardado con el id de tienda (con `output_format` o 2:1) sigue siendo válido: corre por APIMart o KIE
    y Higgsfield queda fuera, porque no reproduce esos campos."""
    old = seedream.store_id("5.0-pro", "text-to-image")
    saved = {"prompt": "a fox", "resolution": "1k", "aspect_ratio": "2:1", "output_format": "png"}
    assert get_catalog().validate(old, saved) == []
    assert get_catalog().validate(old, {**saved, "aspect_ratio": "1:1", "output_format": "jpeg"}) == []
    route = routes_for(PROVIDERS["apimart"].routes(), f"{PRO}/text-to-image")[0]
    assert route.translate(saved)["output_format"] == "png"
    assert get_catalog().get(f"{PRO}/text-to-image")["store_only"] == {
        "output_format": None, "aspect_ratio": ["2:1", "1:2"],
    }  # fmt: skip


async def test_higgsfield_is_left_out_when_a_store_only_field_is_set(env):  # noqa: F811
    _, http, _ = env
    body = (await http.post("/v1/estimate", json={
        "model": seedream.store_id("5.0-pro", "text-to-image"),
        "input": {"prompt": "a fox", "resolution": "1k", "output_format": "png"},
    })).json()  # fmt: skip
    assert "higgsfield" not in {o["provider"] for o in body["options"]}
    assert any("output_format" in e["reason"] for e in body["excluded"] if e["provider"] == "higgsfield")
    # Una relación que solo hacen las tiendas, sin output_format: tampoco queda Higgsfield como opción sin precio
    for mode in ("text-to-image", "edit"):
        extra = {"image_urls": IMG[:1]} if mode == "edit" else {}
        wide = (await http.post("/v1/estimate", json={
            "model": f"{PRO}/{mode}", "input": {"prompt": "a fox", "aspect_ratio": "1:2", **extra},
        })).json()  # fmt: skip
        assert "higgsfield" not in {o["provider"] for o in wide["options"]}
        assert any("aspect_ratio" in e["reason"] for e in wide["excluded"] if e["provider"] == "higgsfield")
    plain = (await http.post("/v1/estimate", json={
        "model": f"{PRO}/text-to-image", "input": {"prompt": "a fox"},
    })).json()  # fmt: skip
    assert "higgsfield" in {o["provider"] for o in plain["options"]}
