"""Mapa de modelos: cada ruta apunta a un modelo del catálogo, traduce una entrada típica sin perder
campos y tiene precio en la tabla del proveedor (copias en tests/fixtures, 2026-10-03 y 2026-10-17)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.pricing import fill_placeholders
from hf_studio.providers import ProviderError
from hf_studio.providers.registry import PROVIDERS
from hf_studio.providers.routes import Spec, routes_for, with_defaults

FIXTURES = Path(__file__).parent / "fixtures"
# Entradas típicas que a propósito no tienen equivalente exacto en ese proveedor.
EXPECTED_UNSUPPORTED = {
    ("apimart", "minimax/h3/text-to-video"),  # aspect_ratio "auto" por defecto
    ("kie", "minimax/h3/text-to-video"),
    # H3 Lite de imagen a video: Higgsfield no exige el fotograma, APIMart sí (sin él sería texto a video)
    ("apimart", "minimax/h3-lite/image-to-video"),
    ("apimart", "minimax/h3-highspeed/text-to-video"),  # «auto» por defecto
    ("kie", "xai/grok-imagine-video/v1.5/reference-to-video"),  # KIE exige al menos una imagen
    # canal -ext: sin imágenes pide una relación explícita, y la duración por defecto (5 s) es menor que su mínimo
    ("apimart", "xai/grok-imagine-video/v1.5/reference-to-video", "grok-imagine-1.5-video-ext"),
    # O3 con referencias y sin formato explícito: APIMart usaría 16:9 y Higgsfield no dice qué hace
    ("apimart", "kling-video/o3/image-reference"),
    ("apimart", "kling-video/o3/video-reference"),
    # GPT Image 2: APIMart convierte el formato «auto» en 1:1; sin formato elegido, la edición va a KIE
    ("apimart", "openai/gpt-image-2/edit"),
    # El final de un borrador necesita el borrador resuelto por el router (proveedor e id de tarea): solo con el id
    # de la generación, el traductor lo rechaza (ver tests/test_store_seedance_draft.py).
    ("apimart", "bytedance/seedance-2.5-draft/final"),
    ("kie", "kling-video/v4.5-preview/finalize-draft"),
    ("kie", "alibaba/qwen-image-3.5/edit"),  # «auto» por defecto; KIE pide una relación
    # Muse con video de entrada: el formato «auto» sigue al video en fal y al prompt en KIE
    ("kie", "meta/muse-video-2/video-to-video"), ("kie", "meta/muse-video-2/continue-video"),
}  # fmt: skip
ROUTED = [
    (name, mid, route.model)
    for name, cls in PROVIDERS.items()
    for mid in sorted(cls.routes())
    for route in routes_for(cls.routes(), mid)
]


def route_of(provider: str, model_id: str, channel: str | None = None):
    """La ruta de un modelo en un proveedor; con varios canales, la de `channel` (o la primera)."""
    routes = routes_for(PROVIDERS[provider].routes(), model_id)
    return next(r for r in routes if channel in (None, r.model))


def requested(model_id: str) -> dict:
    """Lo que pone el usuario: prompt, medios obligatorios y, en referencias, un video."""
    schema = get_catalog().get(model_id)["input_schema"]
    # Solo con prompt si el modelo lo tiene (las herramientas de las tiendas, p. ej. quitar fondo, no).
    base = {"prompt": "a red fox running through snow"} if "prompt" in schema["properties"] else {}
    filled, _ = fill_placeholders(schema, base)
    if "video_urls" in schema["properties"] and "reference" in model_id:
        filled["video_urls"] = ["https://cdn.test/ref.mp4"]
    return filled


def sample(model_id: str) -> dict:
    return with_defaults(get_catalog().get(model_id)["input_schema"], requested(model_id))


def chosen(model_id: str, *extra: str) -> frozenset:
    return frozenset(requested(model_id)) | frozenset(extra)


# Rutas sin precio a propósito: cobran por tokens, por capas o con tarifas ambiguas. Salen como «unavailable»
# y solo se generan si el usuario acepta un costo desconocido.
UNPRICED = {
    ("apimart", "microsoft/mai-image-2.6/text-to-image"), ("apimart", "microsoft/mai-image-2.6/edit"),
    ("apimart", "microsoft/mai-image-2.6-flash/text-to-image"), ("apimart", "microsoft/mai-image-2.6-flash/edit"),
    ("apimart", "microsoft/mai-image-2.7/text-to-image"), ("apimart", "microsoft/mai-image-2.7/edit"),
    ("apimart", "microsoft/mai-image-2.7-flash/text-to-image"), ("apimart", "microsoft/mai-image-2.7-flash/edit"),
    ("apimart", "bytedance/seedream-5.5/layer-decomposition"),
    ("kie", "bytedance/seedream-5.5/layer-decomposition"),
    ("kie", "google/nano-banana-3/layer-decomposition"),
    ("fal", "ideogram/v4.6/layer-decomposition"), ("fal", "topaz/video-upscale"),
    ("apimart", "minimax/h3-image/text-to-image"), ("apimart", "minimax/h3-image/edit"),
    ("apimart", "minimax/h3-image-highspeed/text-to-image"), ("apimart", "minimax/h3-image-highspeed/edit"),
}  # fmt: skip


@pytest.mark.parametrize(("provider", "model_id", "channel"), ROUTED)
def test_route_translates_and_prices_a_typical_request(provider, model_id, channel):
    assert get_catalog().get(model_id), f"{model_id} is not in the catalog"
    route = route_of(provider, model_id, channel)
    prices = json.loads((FIXTURES / f"prices_{provider}.json").read_text(encoding="utf-8"))
    logical = sample(model_id)
    if {(provider, model_id), (provider, model_id, channel)} & EXPECTED_UNSUPPORTED:
        with pytest.raises(ProviderError) as info:
            route.translate(logical, chosen(model_id))
        assert info.value.kind == "unsupported"
        return
    out = route.translate(logical, chosen(model_id))
    assert out and None not in out.values()
    usd = route.price(
        logical, {"input_video_seconds": 5, "input_audio_seconds": 5, "input_image_pixels": 1_000_000}, prices
    )
    if (provider, model_id) in UNPRICED:
        assert usd is None and route.notes, f"{provider} {model_id} must explain why it has no price"
        return
    assert usd is not None and 0 < usd < 10, f"{provider} {model_id}: {usd}"


def test_kling_audio_defaults_on_everywhere():
    """KIE y APIMart apagan el audio de Kling por defecto; Higgsfield lo enciende."""
    logical = sample("kling-video/v3.0/std/text-to-video")
    assert PROVIDERS["kie"].routes()["kling-video/v3.0/std/text-to-video"].translate(logical)["sound"] is True
    assert (
        PROVIDERS["apimart"].routes()["kling-video/v3.0/std/text-to-video"].translate(logical)["audio"]
        is True
    )
    quiet = {**logical, "sound": "off"}
    assert (
        PROVIDERS["apimart"].routes()["kling-video/v3.0/std/text-to-video"].translate(quiet)["audio"] is False
    )


def test_values_without_exact_equivalent_are_unsupported():
    kie = PROVIDERS["kie"].routes()
    with pytest.raises(ProviderError):  # Wan 2.6 no tiene 480p en KIE
        kie["wan/v2.6/image-to-video"].translate({**sample("wan/v2.6/image-to-video"), "resolution": "480p"})
    with pytest.raises(ProviderError):  # cfg_scale distinto del valor por defecto
        kie["kling-video/v3.0/pro/text-to-video"].translate({**sample("kling-video/v3.0/pro/text-to-video"),
                                                             "cfg_scale": 0.9})  # fmt: skip
    with pytest.raises(ProviderError):  # elementos de Kling: ids que KIE no entiende
        kie["kling-video/v3.0/std/text-to-video"].translate({**sample("kling-video/v3.0/std/text-to-video"),
                                                             "elements": ["el_1"]})  # fmt: skip


def test_unknown_field_is_never_dropped_silently():
    spec = Spec("x", "m")
    with pytest.raises(ProviderError) as info:
        spec({"prompt": "p", "brand_new_field": 1})
    assert info.value.kind == "unsupported" and "brand_new_field" in info.value.message


def test_seedance_edit_puts_the_source_video_first():
    logical = sample("bytedance/seedance-2.5/video-edit")
    logical["video_url"] = "https://cdn.test/source.mp4"
    logical["video_urls"] = ["https://cdn.test/extra.mp4"]
    asked = chosen("bytedance/seedance-2.5/video-edit", "video_urls")
    am = PROVIDERS["apimart"].routes()["bytedance/seedance-2.5/video-edit"].translate(logical, asked)
    assert am["video_urls"] == ["https://cdn.test/source.mp4", "https://cdn.test/extra.mp4"]
    assert am["omni_reference_task_type"] == "edit" and am["duration"] == -1 and "video_url" not in am


def test_video_input_price_needs_the_input_length():
    route = PROVIDERS["apimart"].routes()["bytedance/seedance-2.5/video-edit"]
    prices = json.loads((FIXTURES / "prices_apimart.json").read_text(encoding="utf-8"))
    logical = sample("bytedance/seedance-2.5/video-edit")
    assert route.price(logical, {}, prices) is None
    # 8 s de entrada + 8 s de salida (duration -1 = largo de la entrada) a la tarifa 720P-input
    assert route.price(logical, {"input_video_seconds": 8}, prices) == round(
        prices["seedance-2.5|720P-input"] * 16, 4
    )


def test_explicit_choices_without_equivalent_exclude_the_provider():
    """Revisión 28: una semilla fija o un bitrate elegido no se descartan en silencio."""
    kie, am = PROVIDERS["kie"].routes(), PROVIDERS["apimart"].routes()
    mid = "bytedance/seedance-2.5/text-to-video"
    logical = sample(mid)
    assert "bitrate_mode" not in am[mid].translate(logical, chosen(mid))  # valor por defecto: se omite
    for value in ("high", "standard"):
        with pytest.raises(ProviderError):
            am[mid].translate({**logical, "bitrate_mode": value}, chosen(mid, "bitrate_mode"))
    for mid in ("wan/v2.6/text-to-video", "alibaba/happy-horse/v1.1/text-to-video"):
        with pytest.raises(ProviderError):
            kie[mid].translate({**sample(mid), "seed": 123}, chosen(mid, "seed"))
    assert "seed" not in kie["wan/v2.6/text-to-video"].translate(
        {**sample("wan/v2.6/text-to-video"), "seed": -1}, chosen("wan/v2.6/text-to-video", "seed")
    )


def test_grok_ext_channel_keeps_the_request_exact():
    """Canal -ext de APIMart: `image_url` es el primer fotograma (`image_with_roles`), `image_urls` las referencias,
    1080p solo sin referencias y formato explícito sin imágenes o el de la imagen."""
    mid = "xai/grok-imagine-video/v1.5/reference-to-video"
    route = route_of("apimart", mid, "grok-imagine-1.5-video-ext")
    assert route.official is False
    base = {**sample(mid), "duration": 6}
    out = route.translate({**base, "aspect_ratio": "9:16"}, chosen(mid, "duration", "aspect_ratio"))
    assert out["size"] == "9:16" and "aspect_ratio" not in out and "image_urls" not in out
    with_image = {**base, "image_url": "https://cdn.test/a.png", "resolution": "1080p"}
    out = route.translate(with_image, chosen(mid, "duration", "image_url", "resolution"))
    assert out["image_with_roles"] == [{"url": "https://cdn.test/a.png", "role": "first_frame"}]
    assert "image_urls" not in out and "image_url" not in out and "size" not in out
    refs = {**base, "image_urls": ["https://cdn.test/b.png"]}
    assert route.translate(refs, chosen(mid, "duration", "image_urls"))["image_urls"] == [
        "https://cdn.test/b.png"
    ]
    both = route.translate(
        {**refs, "image_url": "https://cdn.test/a.png"}, chosen(mid, "image_url", "image_urls")
    )
    assert [r["role"] for r in both["image_with_roles"]] == ["first_frame", "reference_image"]
    assert (
        route.translate({**base, "duration": 2, "aspect_ratio": "4:3"}, chosen(mid, "duration"))["size"]
        == "4:3"
    )
    for bad in ({**base}, {**with_image, "aspect_ratio": "16:9"}, {**refs, "resolution": "1080p"}):
        with pytest.raises(ProviderError) as info:
            route.translate(bad, chosen(mid, *bad))
        assert info.value.kind == "unsupported"


def _prices(provider: str) -> dict:
    return json.loads((FIXTURES / f"prices_{provider}.json").read_text(encoding="utf-8"))


def _unsupported(route, logical: dict) -> None:
    with pytest.raises(ProviderError) as info:
        route.translate(logical, frozenset(logical))
    assert info.value.kind == "unsupported"


def test_o3_multi_shot_adds_up_the_shots_and_keeps_the_roles():
    route = route_of("apimart", "kling-video/o3/first-last-frame")
    shots = [{"prompt": "a", "duration": 4}, {"prompt": "b", "duration": 6}]
    logical = {**sample("kling-video/o3/first-last-frame"), "first_frame_url": "https://x/f.png",
               "multi_shots": True, "multi_prompt": shots, "sound": "on"}  # fmt: skip
    out = route.translate(logical, frozenset(logical))
    assert out["duration"] == 10 and out["multi_shot"] is True and out["shot_type"] == "customize"
    assert [s["index"] for s in out["multi_prompt"]] == [1, 2] and out["audio"] is True
    assert out["image_with_roles"] == [{"url": "https://x/f.png", "role": "first_frame"}]
    # 10 s con audio en pro, no los 5 s de `duration`
    assert route.price(logical, {}, _prices("apimart")) == round(0.112 * 10, 4)
    intelligent = {**logical, "multi_prompt": None, "shot_type": "intelligent"}
    assert route.translate(intelligent, frozenset(intelligent))["shot_type"] == "intelligence"


def test_omni_routes_refuse_what_apimart_cannot_reproduce():
    ref = route_of("apimart", "kling-video/omni/image-reference")
    base = {**sample("kling-video/omni/image-reference"), "image_urls": ["https://x/a.png"]}
    assert ref.translate(base, frozenset(base))["image_with_roles"][0]["role"] == "reference"
    _unsupported(ref, {**base, "duration": 7})  # O1 solo 5 o 10 s
    _unsupported(ref, {**base, "elements": ["hf-element-id"]})  # ids de Higgsfield
    o3 = route_of("apimart", "kling-video/o3/image-reference")
    framed = {**sample("kling-video/o3/image-reference"), "aspect_ratio": "9:16", "first_frame_url": "https://x/f.png",
              "image_urls": ["https://x/a.png", "https://x/b.png"]}  # fmt: skip
    _unsupported(o3, framed)  # fotogramas con más de dos imágenes
    edit = route_of("apimart", "kling-video/o3/video-edit")
    video = {**sample("kling-video/o3/video-edit"), "video_urls": ["https://x/v.mp4"]}
    _unsupported(edit, {**video, "mode": "4k"})  # sin tarifa de 4K con video
    _unsupported(edit, {**video, "image_urls": ["https://x/a.png"]})  # serían fotograma, no referencia
    out = edit.translate(video, frozenset(video))
    assert (
        out["video_list"] == [{"video_url": "https://x/v.mp4", "refer_type": "base"}]
        and "duration" not in out
    )
    assert edit.price(video, {"input_video_seconds": 8}, _prices("apimart")) == round(0.1344 * 8, 4)
    edit.check(video, {"input_video_seconds": 10})
    with pytest.raises(ProviderError) as info:
        edit.check(video, {"input_video_seconds": 12})  # APIMart edita fuentes de 3-10 s
    assert info.value.kind == "unsupported"


def test_kling_26_and_25_turbo_keep_audio_and_cfg_exact():
    for provider in ("apimart", "kie"):
        route = route_of(provider, "kling-video/v2.6/pro/text-to-video")
        logical = sample("kling-video/v2.6/pro/text-to-video")
        out = route.translate(logical, frozenset(logical))
        assert out.get("audio", out.get("sound")) is True  # Higgsfield lo enciende por defecto
        _unsupported(route, {**logical, "cfg_scale": 0.7})
    turbo = route_of("kie", "kling-video/v2.5-turbo/pro/text-to-video")
    logical = sample("kling-video/v2.5-turbo/pro/text-to-video")
    assert turbo.translate({**logical, "cfg_scale": 0.7}, frozenset(logical))["cfg_scale"] == 0.7
    _unsupported(turbo, {**logical, "cfg_scale": 0.55})  # KIE va en pasos de 0,1
    assert turbo.price(logical, {}, _prices("kie")) == 0.315
    i2v = route_of("kie", "kling-video/v2.6/pro/image-to-video")
    _unsupported(i2v, {**sample("kling-video/v2.6/pro/image-to-video"), "aspect_ratio": "9:16"})


def test_motion_control_26_prices_by_the_motion_video():
    for provider, tier, rate in (("apimart", "std", 0.05712), ("kie", "pro", 0.101)):
        route = route_of(provider, f"kling-video/motion-control/{tier}")
        logical = sample(f"kling-video/motion-control/{tier}")
        assert route.translate(logical, frozenset(logical))
        assert route.price(logical, {"input_video_seconds": 10}, _prices(provider)) == round(rate * 10, 4)
        assert route.price(logical, {}, _prices(provider)) is None


def test_image_routes_refuse_seeds_sizes_and_edits_they_cannot_match():
    for provider in ("apimart", "kie"):
        route = route_of(provider, "z-image/turbo")
        logical = sample("z-image/turbo")
        assert route.translate(logical, frozenset(logical))
        _unsupported(route, {**logical, "seed": 0})
        _unsupported(route, {**logical, "resolution": "2k"})
        _unsupported(route, {**logical, "aspect_ratio": "21:9"})
    grok = route_of("apimart", "xai/grok-imagine-image-2.0")
    logical = sample("xai/grok-imagine-image-2.0")
    edit = {**logical, "image_urls": ["https://x/a.png", "https://x/b.png"]}
    out = grok.translate(edit, frozenset(edit))
    assert "quality" not in out and out["aspect_ratio"] == "auto"
    assert grok.price(edit, {}, _prices("apimart")) == round(0.057 + 2 * 0.0095, 4)
    _unsupported(grok, {**edit, "quality": "low"})
    _unsupported(grok, {**edit, "image_urls": ["https://x/a.png"] * 4})


def test_o3_automatic_multi_shot_refuses_requested_shots():
    route = route_of("apimart", "kling-video/o3/image-reference")
    logical = {**sample("kling-video/o3/image-reference"), "aspect_ratio": "16:9", "multi_shots": True,
               "shot_type": "intelligent", "multi_prompt": [{"prompt": "a", "duration": 4}, {"prompt": "b", "duration": 6}]}  # fmt: skip
    _unsupported(route, logical)  # «intelligence» repartiría los planos solo y se perderían
    automatic = {**logical, "multi_prompt": None}
    assert route.translate(automatic, frozenset(automatic))["shot_type"] == "intelligence"


def test_kling4_translates_frames_mentions_and_prices_video_input():
    k4 = "kling-video/v4.0"
    frames = {
        **sample(f"{k4}/image-to-video"),
        "image_urls": ["https://x/b.png"],
        "end_image_url": "https://x/c.png",
    }
    roles = route_of("apimart", f"{k4}/image-to-video").translate(frames, frozenset(frames))[
        "image_with_roles"
    ]
    assert [r["role"] for r in roles] == ["first_frame", "keyframe", "last_frame"]
    kie_frames = route_of("kie", f"{k4}/image-to-video")
    out = kie_frames.translate(frames, frozenset(frames))
    assert out["keyframe_urls"] == ["https://x/b.png"] and out["last_frame_url"] == "https://x/c.png"
    # 3 s admite 4 fotogramas: primero, tres intermedios y último son 5.
    _unsupported(kie_frames, {**frames, "duration": 3, "image_urls": ["https://x/b.png"] * 3})
    _unsupported(kie_frames, {**frames, "prompt": None})  # KIE exige prompt

    refs = {**sample(f"{k4}/reference-to-video"), "prompt": "@image_1 dances like @video_1", "image_urls": ["https://x/a.png"],
            "video_urls": ["https://x/v.mp4"], "duration": 10, "resolution": "720p"}  # fmt: skip
    apimart = route_of("apimart", f"{k4}/reference-to-video")
    out = apimart.translate(refs, frozenset(refs))
    assert out["prompt"] == "@Image1 dances like @Video1" and out["aspect_ratio"] == "auto"
    # Salida + max(salida, entrada topada en 30 s), a la tarifa con video de entrada.
    assert apimart.price(refs, {"input_video_seconds": 40}, _prices("apimart")) == round(0.084 * (10 + 30), 4)
    assert route_of("kie", f"{k4}/reference-to-video").price(
        refs, {"input_video_seconds": 8}, _prices("kie")
    ) == round(0.085 * 20, 4)
    with pytest.raises(ProviderError):
        apimart.check(refs, {"input_video_seconds": 31})
    kie_refs = route_of("kie", f"{k4}/reference-to-video")
    kie_refs.check(refs, {"input_video_seconds": 30})
    for seconds in (1.5, 31):  # KIE: cada referencia dura de 2 a 30 s
        with pytest.raises(ProviderError):
            kie_refs.check(refs, {"input_video_seconds": seconds})
    _unsupported(kie_refs, {**refs, "prompt": "x" * 8001})  # KIE: prompts de hasta 8000 caracteres

    edit = {**sample(f"{k4}/video-edit"), "video_url": "https://x/v.mp4"}
    route = route_of("apimart", f"{k4}/video-edit")
    # «adaptive» no se envía: la salida sigue al video de origen. APIMart no toma videos de referencia al editar.
    assert "aspect_ratio" not in route.translate(edit, frozenset(edit))
    _unsupported(route, {**edit, "video_urls": ["https://x/r.mp4"]})
    assert not routes_for(PROVIDERS["kie"].routes(), f"{k4}/video-edit")


def test_kie_no_longer_sells_seedance():
    """KIE lo retiró el 2026-12-18 (tarifas y documentación); los modelos siguen por otros proveedores."""
    assert not [m for m in PROVIDERS["kie"].routes() if "seedance" in m]
    assert get_catalog().get("bytedance/seedance-2.0/text-to-video")
    assert get_catalog().get("bytedance/seedance-1.0-lite/text-to-video") is None  # solo lo vendía KIE
