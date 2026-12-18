"""HappyWan en APIMart y KIE (`store/happywan.py`): traducción por modo y precio con y sin video de entrada.
Sin gastar créditos: precios de tests/fixtures."""

from __future__ import annotations

import pytest

from hf_studio.catalog import get_catalog
from hf_studio.providers import ProviderError
from tests.test_routes import _prices, route_of, sample

FAMILIES = ("happy-wan", "happy-wan-prime")
MODES = ("text-to-video", "image-to-video", "reference-to-video", "video-edit", "video-extend")
FIRST = "https://x/first.png"
LAST = "https://x/last.png"
VIDEO = "https://x/source.mp4"


def _id(family: str, mode: str) -> str:
    return f"alibaba/{family}/{mode}"


@pytest.mark.parametrize("family", FAMILIES)
def test_every_mode_routes_to_the_matching_model(family):
    prime = family.endswith("prime")
    for mode in MODES:
        assert route_of("apimart", _id(family, mode)).model == ("happywan-prime" if prime else "happywan")
        assert route_of("kie", _id(family, mode)).model == (
            "happywan/video-prime" if prime else "happywan/video"
        )


def test_text_to_video_maps_auto_ratio_audio_and_resolution():
    mid = _id("happy-wan", "text-to-video")
    logical = {**sample(mid), "resolution": "720p", "generate_audio": False}
    expected = {"prompt": "a red fox running through snow", "duration": 5, "resolution": "720P",
                "aspect_ratio": "adaptive", "audio": False}  # fmt: skip
    assert route_of("apimart", mid).translate(logical) == expected
    assert route_of("kie", mid).translate(logical) == expected


def test_frames_use_roles_on_apimart_and_frame_urls_on_kie():
    mid = _id("happy-wan", "image-to-video")
    logical = {**sample(mid), "image_url": FIRST, "end_image_url": LAST}
    apimart = route_of("apimart", mid).translate(logical)
    assert apimart["image_with_roles"] == [
        {"url": FIRST, "role": "first_frame"},
        {"url": LAST, "role": "last_frame"},
    ]
    assert "image_url" not in apimart and "end_image_url" not in apimart
    kie = route_of("kie", mid).translate(logical)
    assert kie["first_frame_url"] == FIRST and kie["last_frame_url"] == LAST
    only_first = route_of("apimart", mid).translate(
        {**sample(mid), "image_url": FIRST, "end_image_url": None}
    )
    assert only_first["image_with_roles"] == [{"url": FIRST, "role": "first_frame"}]


def test_image_references_are_marked_as_references():
    mid = _id("happy-wan", "reference-to-video")
    logical = {**sample(mid), "image_urls": [FIRST], "audio_urls": [], "video_urls": []}
    apimart = route_of("apimart", mid).translate(logical)
    assert apimart["generation_type"] == "reference" and apimart["omni_reference_task_type"] == "reference"
    assert "audio_urls" not in apimart and "video_urls" not in apimart
    kie = route_of("kie", mid).translate(logical)
    assert kie["reference_image_urls"] == [FIRST] and kie["reference_task_type"] == "reference"
    assert "reference_video_urls" not in kie


def test_edit_and_extend_send_the_source_as_a_video_list():
    edit = _id("happy-wan", "video-edit")
    logical = {**sample(edit), "video_url": VIDEO, "image_urls": [FIRST]}
    apimart = route_of("apimart", edit).translate(logical)
    assert apimart["video_urls"] == [VIDEO] and apimart["omni_reference_task_type"] == "edit"
    assert apimart["generation_type"] == "reference" and "duration" not in apimart
    kie = route_of("kie", edit).translate(logical)
    assert kie["reference_video_urls"] == [VIDEO] and kie["reference_image_urls"] == [FIRST]
    assert (
        kie["reference_task_type"] == "edit" and kie["duration"] == -1 and kie["aspect_ratio"] == "adaptive"
    )
    extend = _id("happy-wan", "video-extend")
    logical = {**sample(extend), "video_url": VIDEO, "duration": 8}
    assert route_of("apimart", extend).translate(logical)["omni_reference_task_type"] == "extend"
    kie = route_of("kie", extend).translate(logical)
    assert kie["reference_task_type"] == "extend" and kie["duration"] == 8


def test_standard_bills_output_plus_input_at_one_rate():
    apimart, kie = _prices("apimart"), _prices("kie")
    t2v = {**sample(_id("happy-wan", "text-to-video")), "resolution": "480p"}
    assert route_of("apimart", _id("happy-wan", "text-to-video")).price(t2v, {}, apimart) == round(
        5 * 0.0428568, 4
    )
    assert route_of("kie", _id("happy-wan", "text-to-video")).price(t2v, {}, kie) == 0.25
    mid = _id("happy-wan", "reference-to-video")
    refs = {**sample(mid), "resolution": "720p"}
    assert route_of("kie", mid).price(refs, {"input_video_seconds": 10}, kie) == 1.5  # (5 + 10) × 0,10
    assert route_of("apimart", mid).price(refs, {"input_video_seconds": 10}, apimart) == round(
        15 * 0.0857144, 4
    )
    assert route_of("kie", mid).price(refs, {}, kie) is None  # falta la duración del video


def test_prime_bills_input_and_output_at_their_own_rates():
    apimart, kie = _prices("apimart"), _prices("kie")
    edit = _id("happy-wan-prime", "video-edit")
    logical = {**sample(edit), "resolution": "1080p"}
    # El ejemplo de la documentación: 10 s de origen y 10 s editados a 1080p.
    assert route_of("kie", edit).price(logical, {"input_video_seconds": 10}, kie) == 4.48
    route = route_of("apimart", edit)
    assert route.price(logical, {"input_video_seconds": 10}, apimart) == round(
        10 * 0.2571432 + 10 * 0.1542856, 4
    )
    # APIMart retiene 45 s de salida más la entrada.
    assert route.reserve(logical, {"input_video_seconds": 10}, apimart) == round(
        45 * 0.2571432 + 10 * 0.1542856, 4
    )
    assert route.settles_later and route.notes
    extend = _id("happy-wan-prime", "video-extend")
    logical = {**sample(extend), "resolution": "480p", "duration": 5}
    assert route_of("kie", extend).price(logical, {"input_video_seconds": 8}, kie) == round(
        5 * 0.068 + 8 * 0.0408, 4
    )


@pytest.mark.parametrize("provider", ("apimart", "kie"))
def test_input_videos_over_45_seconds_or_too_short_are_refused(provider):
    mid = _id("happy-wan", "video-extend")
    route = route_of(provider, mid)
    logical = {**sample(mid), "video_url": VIDEO}
    for seconds in (46, 1):
        with pytest.raises(ProviderError) as info:
            route.check(logical, {"input_video_seconds": seconds})
        assert info.value.kind == "unsupported"
    route.check(logical, {"input_video_seconds": 45})


@pytest.mark.parametrize("provider", ("apimart", "kie"))
def test_reference_without_media_is_unsupported(provider):
    mid = _id("happy-wan", "reference-to-video")
    logical = {**sample(mid), "image_urls": [], "video_urls": [], "audio_urls": []}
    with pytest.raises(ProviderError) as info:
        route_of(provider, mid).translate(logical)
    assert info.value.kind == "unsupported"


@pytest.mark.parametrize("provider", ("apimart", "kie"))
@pytest.mark.parametrize("family", FAMILIES)
def test_prompts_longer_than_20000_characters_are_never_cut(provider, family):
    """Higgsfield admite 25.000 caracteres; APIMart los recorta a 20.000 y KIE no admite más."""
    for mode in MODES:
        mid = _id(family, mode)
        route = route_of(provider, mid)
        assert route.translate({**sample(mid), "prompt": "x" * 20000})["prompt"] == "x" * 20000
        with pytest.raises(ProviderError) as info:
            route.translate({**sample(mid), "prompt": "x" * 20001})
        assert info.value.kind == "unsupported"


def test_prime_4k_sdr_and_hdr():
    apimart, kie = _prices("apimart"), _prices("kie")
    mid = _id("happy-wan-prime", "text-to-video")
    sdr = {**sample(mid), "resolution": "4k", "aspect_ratio": "DCI"}
    hdr = {**sdr, "dynamic_range": "hdr"}
    for provider in ("apimart", "kie"):
        out = route_of(provider, mid).translate(hdr)
        assert (out["resolution"], out["dynamic_range"], out["aspect_ratio"]) == ("4K", "hdr", "DCI")
    assert route_of("apimart", mid).price(sdr, {}, apimart) == round(5 * 0.4852944, 4)
    assert route_of("apimart", mid).price(hdr, {}, apimart) == round(5 * 0.5588232, 4)
    assert route_of("kie", mid).price(sdr, {}, kie) == 2.55
    assert route_of("kie", mid).price(hdr, {}, kie) == 2.95
    extend = _id("happy-wan-prime", "video-extend")
    source = {**sample(extend), "resolution": "4k", "dynamic_range": "hdr"}
    assert route_of("kie", extend).price(source, {"input_video_seconds": 10}, kie) == round(2.95 + 3.1, 4)
    frames = _id("happy-wan-prime", "image-to-video")
    for provider in ("apimart", "kie"):  # UHD y DCI no van con primer o último fotograma
        with pytest.raises(ProviderError):
            route_of(provider, frames).translate(
                {**sample(frames), "resolution": "4k", "aspect_ratio": "UHD"}
            )


def test_hdr_and_uhd_need_4k():
    catalog = get_catalog()
    mid, base = _id("happy-wan-prime", "text-to-video"), {"prompt": "a fox"}
    assert (
        catalog.validate(mid, {**base, "resolution": "4k", "dynamic_range": "hdr", "aspect_ratio": "UHD"})
        == []
    )
    assert catalog.validate(mid, {**base, "resolution": "1080p", "dynamic_range": "hdr"})
    assert catalog.validate(mid, {**base, "resolution": "1080p", "aspect_ratio": "UHD"})
    assert catalog.validate(_id("happy-wan", "text-to-video"), {**base, "resolution": "4k"})  # solo Prime
