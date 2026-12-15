"""Imágenes de Google en las tiendas (`store/google_image.py`): Nano Banana e Imagen 4. Sin gastar créditos."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from hf_studio.providers.apimart import APIMartProvider
from hf_studio.providers.kie import KIEProvider
from hf_studio.providers.routes import with_defaults
from hf_studio.store import google_image as g
from tests.test_providers import KEYS, mock, settings

FIXTURES = Path(__file__).parent / "fixtures"
PRICES = {
    name: json.loads((FIXTURES / f"prices_{name}.json").read_text(encoding="utf-8"))
    for name in ("apimart", "kie")
}
IMG = "https://cdn.test/a.png"
ROUTES = {"apimart": g.apimart(), "kie": g.kie()}
# Nano Banana 3: texto a imagen y edición van por KIE y APIMart (ext); estas herramientas, solo por KIE
NB3_KIE_ONLY = {
    "google/nano-banana-3/layer-decomposition",
    "google/nano-banana-3/upscale",
    "google/nano-banana-3/segment",
}


def logical(model_id: str, **extra) -> dict:
    return with_defaults(get_catalog().get(model_id)["input_schema"], {"prompt": "a fox", **extra})


def body(provider: str, model_id: str, **extra) -> dict:
    return ROUTES[provider][model_id].translate(logical(model_id, **extra))


def price(provider: str, model_id: str, **extra) -> float | None:
    return ROUTES[provider][model_id].price(logical(model_id, **extra), {}, PRICES[provider])


def refused(provider: str, model_id: str, **extra) -> None:
    with pytest.raises(ProviderError) as info:
        body(provider, model_id, **extra)
    assert info.value.kind == "unsupported"


def test_every_model_is_in_the_catalog_with_a_route():
    ids = {m["id"] for m in g.MODELS}
    assert len(ids) == 18
    for model_id in ids:
        assert get_catalog().get(model_id)["store"] is True
        assert model_id in ROUTES["apimart"] or model_id in ROUTES["kie"]
    # Imagen 4 (APIMart lo retiró en 2026-12) y las herramientas de Nano Banana 3 solo están en KIE
    assert set(ROUTES["kie"]) == ids
    assert set(ROUTES["apimart"]) == ids - {
        "google/imagen-4/text-to-image",
        "google/imagen-4/fast/text-to-image",
        "google/imagen-4/ultra/text-to-image",
        *NB3_KIE_ONLY,
    }
    assert all(not r.official for r in ROUTES["apimart"].values())
    assert g.APIMART_IMAGE_MODELS == {r.model for r in ROUTES["apimart"].values()}
    for model in g.APIMART_IMAGE_MODELS:
        assert APIMartProvider._submit_path(model) == "/v1/images/generations"


@pytest.mark.parametrize(
    ("model_id", "apimart", "kie"),
    [
        ("google/nano-banana/text-to-image",
         {"prompt": "a fox", "size": "1:1"},
         {"prompt": "a fox", "aspect_ratio": "1:1"}),
        ("google/nano-banana-2/text-to-image",
         {"prompt": "a fox", "size": "1:1", "resolution": "1K"},
         {"prompt": "a fox", "aspect_ratio": "1:1", "resolution": "1K"}),
        ("google/nano-banana-2.1/text-to-image",
         {"prompt": "a fox", "size": "1:1", "resolution": "1K"},
         {"prompt": "a fox", "aspect_ratio": "1:1", "resolution": "1K"}),
        ("google/nano-banana-2-lite/text-to-image",
         {"prompt": "a fox", "size": "1:1", "n": 1},
         {"prompt": "a fox", "aspect_ratio": "1:1"}),
        ("google/nano-banana-pro/text-to-image",
         {"prompt": "a fox", "size": "1:1", "resolution": "1K"},
         {"prompt": "a fox", "aspect_ratio": "1:1", "resolution": "1K"}),
    ],
)  # fmt: skip
def test_text_to_image_bodies(model_id, apimart, kie):
    assert body("apimart", model_id) == apimart
    assert body("kie", model_id) == kie


def test_edit_bodies_name_the_images_as_each_model_expects():
    for family in (
        "nano-banana",
        "nano-banana-2",
        "nano-banana-2.1",
        "nano-banana-2-lite",
        "nano-banana-pro",
    ):
        model_id = f"google/{family}/edit"
        sent = body("apimart", model_id, image_urls=[IMG])
        assert sent["image_urls"] == [IMG] and sent["size"] == "auto"
    assert body("kie", "google/nano-banana/edit", image_urls=[IMG]) == {
        "prompt": "a fox", "aspect_ratio": "auto", "image_urls": [IMG],
    }  # fmt: skip
    assert body("kie", "google/nano-banana-2-lite/edit", image_urls=[IMG])["image_urls"] == [IMG]
    for family in ("nano-banana-2", "nano-banana-2.1", "nano-banana-pro"):
        sent = body("kie", f"google/{family}/edit", image_urls=[IMG], resolution="4k")
        assert sent == {"prompt": "a fox", "aspect_ratio": "auto", "resolution": "4K", "image_input": [IMG]}
    assert ROUTES["kie"]["google/nano-banana/edit"].model == "google/nano-banana-edit"
    assert ROUTES["kie"]["google/nano-banana/text-to-image"].model == "google/nano-banana"


def test_google_search_only_runs_on_apimart():
    model_id = "google/nano-banana-2/text-to-image"
    assert body("apimart", model_id, google_search=True, google_image_search=True) == {
        "prompt": "a fox", "size": "1:1", "resolution": "1K", "google_search": True, "google_image_search": True,
    }  # fmt: skip
    refused("kie", model_id, google_search=True)


def test_imagen_seed_and_negative_prompt():
    kie = body("kie", "google/imagen-4/text-to-image", seed=42, negative_prompt="blur", aspect_ratio="auto")
    assert kie == {"prompt": "a fox", "negative_prompt": "blur", "aspect_ratio": "auto", "seed": "42"}
    assert body("kie", "google/imagen-4/fast/text-to-image", seed=42)["seed"] == 42  # entero en fast
    assert ROUTES["kie"]["google/imagen-4/ultra/text-to-image"].model == "google/imagen4-ultra"
    assert "google/imagen-4/text-to-image" not in ROUTES["apimart"]


@pytest.mark.parametrize(
    ("provider", "model_id", "extra"),
    [
        ("apimart", "google/nano-banana/text-to-image", {"prompt": "x" * 1001}),
        ("apimart", "google/nano-banana/edit", {"image_urls": [IMG] * 15}),
        ("kie", "google/nano-banana/edit", {"image_urls": [IMG] * 11}),
        ("kie", "google/nano-banana-2/text-to-image", {"resolution": "0.5k"}),
        ("kie", "google/nano-banana-2/edit", {"image_urls": [IMG] * 11}),
        ("kie", "google/nano-banana-2.1/edit", {"image_urls": [IMG] * 11}),
        ("apimart", "google/nano-banana-2-lite/text-to-image", {"aspect_ratio": "1:8"}),
        ("kie", "google/nano-banana-2-lite/text-to-image", {"num_images": 2}),
        ("kie", "google/nano-banana-pro/edit", {"image_urls": [IMG] * 9}),
    ],
)  # fmt: skip
def test_requests_without_an_exact_equivalent_are_unsupported(provider, model_id, extra):
    refused(provider, model_id, **extra)


def test_prices_follow_resolution_and_count():
    assert price("apimart", "google/nano-banana/text-to-image") == 0.008
    assert price("apimart", "google/nano-banana-2/text-to-image", resolution="0.5k") == 0.015
    assert price("apimart", "google/nano-banana-2/text-to-image", resolution="4k") == 0.018
    assert price("apimart", "google/nano-banana-2.1/text-to-image", resolution="2k") == 0.014
    assert price("apimart", "google/nano-banana-2-lite/text-to-image", num_images=3) == 0.024
    # Pro en APIMart: `default` vale para 1K y 2K
    assert price("apimart", "google/nano-banana-pro/text-to-image", resolution="2k") == 0.02
    assert price("apimart", "google/nano-banana-pro/text-to-image", resolution="4k") == 0.03
    assert price("kie", "google/nano-banana/edit", image_urls=[IMG]) == 0.02
    assert price("kie", "google/nano-banana-2/text-to-image", resolution="2k") == 0.06
    assert price("kie", "google/nano-banana-2.1/text-to-image", resolution="4k") == 0.045
    assert price("kie", "google/nano-banana-pro/text-to-image", resolution="2k") == 0.09
    assert price("kie", "google/nano-banana-pro/text-to-image", resolution="4k") == 0.12
    assert price("kie", "google/nano-banana-2-lite/text-to-image") == 0.02
    assert price("kie", "google/imagen-4/fast/text-to-image") == 0.02
    assert price("kie", "google/imagen-4/ultra/text-to-image") == 0.06


async def test_kie_sends_nano_banana_2_through_the_unified_api():
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"code": 200, "data": {"taskId": "t-1"}})

    kie = KIEProvider(settings(**KEYS), mock(handler))
    route = ROUTES["kie"]["google/nano-banana-2/edit"]
    args = route.translate(logical("google/nano-banana-2/edit", image_urls=[IMG]))
    submitted = await kie.submit_job(route.model, args, "https://cb")
    assert submitted.request_id == "t-1" and submitted.status_url is None
    assert sent == [("/api/v1/jobs/createTask", {
        "model": "nano-banana-2", "callBackUrl": "https://cb",
        "input": {"prompt": "a fox", "aspect_ratio": "auto", "resolution": "1K", "image_input": [IMG]},
    })]  # fmt: skip


# --- Nano Banana 3 ---------------------------------------------------------------------------


def test_nano_banana_3_schema_and_notes_say_where_it_runs():
    for model_id in NB3_KIE_ONLY:
        entry = get_catalog().get(model_id)
        assert "through KIE" in entry["summary"] and "APIMart" not in entry["summary"]
        assert "KIE" in entry["notes"][0] and "Higgsfield" in entry["notes"][0]
    for mode in ("text-to-image", "edit"):
        entry = get_catalog().get(f"google/nano-banana-3/{mode}")
        assert "APIMart or KIE" in entry["summary"]
        assert entry["notes"][0] == g.STORE_NOTE.format(name="Nano Banana 3")
    schema = get_catalog().get("google/nano-banana-3/edit")["input_schema"]["properties"]
    assert schema["resolution"]["enum"] == ["1k", "2k", "4k", "8k"]
    assert schema["background"] == {**schema["background"], "enum": g.BACKGROUNDS, "default": "auto"}
    assert schema["image_urls"]["maxItems"] == 14
    assert schema["aspect_ratio"]["enum"] == g.RATIOS_15


def test_nano_banana_3_bodies():
    assert body("kie", "google/nano-banana-3/text-to-image") == {
        "prompt": "a fox", "aspect_ratio": "1:1", "resolution": "1K", "background": "auto",
    }  # fmt: skip
    sent = body(
        "kie", "google/nano-banana-3/edit", image_urls=[IMG] * 14, resolution="8k", aspect_ratio="1:8",
        background="transparent",
    )  # fmt: skip
    assert sent == {
        "prompt": "a fox", "aspect_ratio": "1:8", "resolution": "8K", "background": "transparent",
        "image_input": [IMG] * 14,
    }  # fmt: skip
    assert ROUTES["kie"]["google/nano-banana-3/edit"].model == "nano-banana-3"


@pytest.mark.parametrize(
    "extra",
    [
        {"image_urls": [IMG] * 15},
        {"image_urls": ["https://cdn.test/a.webp"], "background": "transparent"},
        {"image_urls": [IMG, "https://cdn.test/b.WEBP?x=1"], "background": "opaque"},
    ],
)
def test_nano_banana_3_refuses_what_kie_rejects(extra):
    refused("kie", "google/nano-banana-3/edit", **extra)


def test_nano_banana_3_takes_any_image_with_the_automatic_background():
    for ref in ("https://cdn.test/a.webp", "https://cdn.test/no-extension", "https://cdn.test/a.JPEG"):
        assert body("kie", "google/nano-banana-3/edit", image_urls=[ref])["image_input"] == [ref]
    assert body(
        "kie", "google/nano-banana-3/edit", image_urls=["https://cdn.test/no-extension"], background="transparent"
    )["background"] == "transparent"  # fmt: skip


def test_nano_banana_3_prices_follow_the_resolution():
    assert price("kie", "google/nano-banana-3/text-to-image") == 0.02
    assert price("kie", "google/nano-banana-3/edit", image_urls=[IMG], resolution="2k") == 0.03
    assert price("kie", "google/nano-banana-3/text-to-image", resolution="4k") == 0.045
    assert price("kie", "google/nano-banana-3/text-to-image", resolution="8k") == 0.09


def test_nano_banana_3_layer_decomposition_is_unpriced_and_checks_its_image():
    model_id = "google/nano-banana-3/layer-decomposition"
    route = ROUTES["kie"][model_id]
    assert route.model == "nano-banana-3-layer-decomposition"
    sent = route.translate(with_defaults(get_catalog().get(model_id)["input_schema"], {"image_url": IMG}))
    assert sent == {"image_url": IMG, "resolution": "1K"}
    sent = route.translate(
        with_defaults(get_catalog().get(model_id)["input_schema"],
                      {"image_url": IMG, "prompt": "the baker", "resolution": "8k"})
    )  # fmt: skip
    assert sent == {"image_url": IMG, "prompt": "the baker", "resolution": "8K"}
    assert route.price({"image_url": IMG, "resolution": "1k"}, {}, PRICES["kie"]) is None
    assert route.notes and "unknown" in route.notes[0]
    with pytest.raises(ProviderError) as info:
        route.translate({"image_url": "https://cdn.test/a.webp", "resolution": "1k"})
    assert info.value.kind == "unsupported"


async def test_kie_sends_nano_banana_3_through_the_unified_api():
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"code": 200, "data": {"taskId": "t-3"}})

    kie = KIEProvider(settings(**KEYS), mock(handler))
    route = ROUTES["kie"]["google/nano-banana-3/edit"]
    args = route.translate(logical("google/nano-banana-3/edit", image_urls=[IMG], resolution="2k"))
    submitted = await kie.submit_job(route.model, args, "https://cb")
    assert submitted.request_id == "t-3" and submitted.status_url is None
    assert sent == [("/api/v1/jobs/createTask", {
        "model": "nano-banana-3", "callBackUrl": "https://cb",
        "input": {"prompt": "a fox", "aspect_ratio": "auto", "resolution": "2K", "background": "auto",
                  "image_input": [IMG]},
    })]  # fmt: skip


# --- Nano Banana 3 Ext en APIMart (canal no oficial) --------------------------------------------


def test_nano_banana_3_ext_bodies_use_aspect_ratio_and_background():
    route = ROUTES["apimart"]["google/nano-banana-3/edit"]
    assert route.model == "nano-banana-3-ext" and route.official is False
    assert "nano-banana-3-ext" in g.APIMART_IMAGE_MODELS
    assert body("apimart", "google/nano-banana-3/text-to-image") == {
        "prompt": "a fox", "aspect_ratio": "1:1", "resolution": "1K", "background": "auto",
    }  # fmt: skip
    sent = body(
        "apimart", "google/nano-banana-3/edit", image_urls=[IMG] * 14, resolution="8k", aspect_ratio="1:8",
        background="transparent",
    )  # fmt: skip
    assert sent == {
        "prompt": "a fox", "aspect_ratio": "1:8", "resolution": "8K", "background": "transparent",
        "image_urls": [IMG] * 14,
    }  # fmt: skip
    # APIMart Ext no exige PNG o JPEG en las referencias con fondo transparente (KIE sí)
    webp = body(
        "apimart", "google/nano-banana-3/edit", image_urls=["https://cdn.test/a.webp"], background="opaque"
    )
    assert webp["image_urls"] == ["https://cdn.test/a.webp"]
    refused("apimart", "google/nano-banana-3/edit", image_urls=[IMG] * 15)


def test_nano_banana_3_ext_is_cheaper_than_kie_at_every_tier():
    for res, apimart, kie in (
        ("1k", 0.012, 0.02),
        ("2k", 0.014, 0.03),
        ("4k", 0.018, 0.045),
        ("8k", 0.02, 0.09),
    ):
        assert price("apimart", "google/nano-banana-3/text-to-image", resolution=res) == apimart
        assert price("apimart", "google/nano-banana-3/edit", image_urls=[IMG], resolution=res) == apimart
        assert price("kie", "google/nano-banana-3/text-to-image", resolution=res) == kie


async def test_apimart_sends_nano_banana_3_ext_to_the_image_endpoint():
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"code": 200, "data": [{"status": "submitted", "task_id": "t-nb3"}]})

    apimart = APIMartProvider(settings(**KEYS), mock(handler))
    route = ROUTES["apimart"]["google/nano-banana-3/text-to-image"]
    args = route.translate(
        logical("google/nano-banana-3/text-to-image", resolution="2k", aspect_ratio="16:9")
    )
    submitted = await apimart.submit_job(route.model, args)
    assert submitted.request_id == "t-nb3"
    assert sent == [("/v1/images/generations", {
        "model": "nano-banana-3-ext", "prompt": "a fox", "aspect_ratio": "16:9", "resolution": "2K",
        "background": "auto",
    })]  # fmt: skip


# --- Nano Banana 3 Upscale y Segment (solo KIE) ------------------------------------------------


def tool(model_id: str, **args) -> dict:
    return with_defaults(get_catalog().get(model_id)["input_schema"], args)


def test_nano_banana_3_upscale_body_and_price():
    route = ROUTES["kie"][g.NB3_UPSCALE_ID]
    assert route.model == "nano-banana-3-upscale"
    assert route.translate(tool(g.NB3_UPSCALE_ID, image_url=IMG)) == {
        "image_url": IMG, "resolution": "2K", "output_format": "jpeg",
    }  # fmt: skip
    assert route.translate(tool(g.NB3_UPSCALE_ID, image_url=IMG, resolution="8k", output_format="png")) == {
        "image_url": IMG, "resolution": "8K", "output_format": "png",
    }  # fmt: skip
    for res, usd in (("2k", 0.03), ("4k", 0.045), ("8k", 0.09)):
        assert route.price(tool(g.NB3_UPSCALE_ID, image_url=IMG, resolution=res), {}, PRICES["kie"]) == usd
    with pytest.raises(ProviderError) as info:
        route.translate(tool(g.NB3_UPSCALE_ID, image_url="https://cdn.test/a.webp"))
    assert info.value.kind == "unsupported"
    assert get_catalog().validate(g.NB3_UPSCALE_ID, {"image_url": IMG, "resolution": "1k"})  # sin 1K
    assert get_catalog().validate(g.NB3_UPSCALE_ID, {"image_url": IMG, "prompt": "x"})  # sin prompt


def test_nano_banana_3_segment_bills_one_image_per_object():
    route = ROUTES["kie"][g.NB3_SEGMENT_ID]
    assert route.model == "nano-banana-3-segment"
    objects = ["the mint green bicycle", "the glass greenhouse"]
    logical_in = tool(g.NB3_SEGMENT_ID, image_url=IMG, objects=objects)
    assert route.translate(logical_in) == {
        "image_url": IMG, "objects": objects, "placement": "original", "resolution": "1K",
    }  # fmt: skip
    assert route.price(logical_in, {}, PRICES["kie"]) == 0.04
    six = tool(g.NB3_SEGMENT_ID, image_url=IMG, objects=["a"] * 6, resolution="8k")
    assert route.price(six, {}, PRICES["kie"]) == 0.54
    # Solo la imagen marcada: una imagen
    marked = tool(g.NB3_SEGMENT_ID, image_url=IMG, marked_image_url="https://cdn.test/m.png", resolution="2k")
    assert route.translate(marked) == {
        "image_url": IMG, "marked_image_url": "https://cdn.test/m.png", "placement": "original", "resolution": "2K",
    }  # fmt: skip
    assert route.price(marked, {}, PRICES["kie"]) == 0.03
    both = tool(g.NB3_SEGMENT_ID, image_url=IMG, objects=["the dog"], marked_image_url=IMG, prompt="no shadow",
                placement="centered")  # fmt: skip
    assert route.translate(both)["prompt"] == "no shadow" and route.translate(both)["placement"] == "centered"
    assert route.price(both, {}, PRICES["kie"]) == 0.02


def test_nano_banana_3_segment_needs_objects_or_a_marked_image():
    catalog = get_catalog()
    assert catalog.validate(g.NB3_SEGMENT_ID, {"image_url": IMG})
    assert not catalog.validate(g.NB3_SEGMENT_ID, {"image_url": IMG, "objects": ["the cat"]})
    assert not catalog.validate(g.NB3_SEGMENT_ID, {"image_url": IMG, "marked_image_url": IMG})
    assert catalog.validate(g.NB3_SEGMENT_ID, {"image_url": IMG, "objects": ["a"] * 7})
    assert catalog.validate(g.NB3_SEGMENT_ID, {"image_url": IMG, "objects": ["x" * 201]})
    route = ROUTES["kie"][g.NB3_SEGMENT_ID]
    for bad in (
        {"image_url": IMG, "resolution": "1k"},
        {"image_url": "https://cdn.test/a.webp", "objects": ["a"], "resolution": "1k"},
        {"image_url": IMG, "marked_image_url": "https://cdn.test/m.gif", "resolution": "1k"},
    ):
        with pytest.raises(ProviderError) as info:
            route.translate(bad)
        assert info.value.kind == "unsupported"
