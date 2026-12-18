import pytest

from hf_studio.pricing import approximate, fill_placeholders, normalize

SEEDANCE = (
    "Token-metered pricing. Billable video tokens = ceil(generated video seconds × output width × output height"
    " × 24 fps / 1024). Image and audio references do not count as video input. Per 1,000 video tokens:"
    " 480p/720p/1080p $0.014, 4K $0.008. Rates shown are before any applicable customer discount."
)
EDIT = (
    "Token-metered pricing. Billable video tokens = ceil((input video seconds + generated video seconds) × output"
    " width × output height × 24 fps / 1024). Image and audio references do not count as video input. Per 1,000"
    " video tokens: without video input — 480p/720p/1080p $0.014, 4K $0.008; with video input — 480p/720p/1080p"
    " $0.0084, 4K $0.0048 (0.6× the standard rate). Rates shown are before any applicable customer discount."
)
PER_SECOND = "Priced per generated second by resolution: 480p $0.05, 720p $0.10, or 1080p $0.20. Rates shown are before any applicable customer discount."
INPUT_SECOND = "Per-second pricing. Each second of input video costs $0.318 at 480p or $0.681 at 720p. Input duration is rounded up to the nearest whole second."


def test_seedance_text_to_video_matches_published_formula():
    r = approximate(SEEDANCE, {"duration": 5, "resolution": "720p", "aspect_ratio": "16:9"}, {})
    # ceil(5 × 1280 × 720 × 24 / 1024) = 108000 tokens × $0.014/1K
    assert round(r["usd"], 3) == 1.512 and r["missing"] == []


def test_video_input_uses_discounted_rate_and_needs_duration():
    args = {"duration": 5, "resolution": "480p", "aspect_ratio": "16:9", "video_url": "https://x/v.mp4"}
    assert approximate(EDIT, args, {})["missing"] == ["input video duration"]
    r = approximate(EDIT, args, {"input_video_seconds": 5})
    assert "$0.0084" in r["basis"] and r["usd"] > approximate(EDIT, args, {})["usd"]


def test_per_second_and_input_second_formulas():
    assert approximate(PER_SECOND, {"duration": 8, "resolution": "1080p"}, {})["usd"] == 1.6
    assert approximate(INPUT_SECOND, {"resolution": "720p"}, {})["usd"] is None
    assert approximate(INPUT_SECOND, {"resolution": "720p"}, {"input_video_seconds": 4.2})["usd"] == 5 * 0.681


def test_placeholders_follow_conditional_schema():
    schema = {
        "if": {"required": ["image_urls"]},
        "else": {"required": ["video_urls"]},
        "required": [],
        "properties": {"image_urls": {"type": "array"}, "video_urls": {"type": "array"}},
    }
    filled, added = fill_placeholders(schema, {})
    assert added == ["video_urls"] and filled["video_urls"][0].endswith(".mp4")
    filled, added = fill_placeholders(schema, {"image_urls": ["https://x/a.png"]})
    assert added == []


def test_exact_estimate_keeps_discount():
    raw = {"type": "estimate", "credits": "8.568", "usd": "0.536", "discount": {"percentage": "15.00"}}
    r = normalize(raw, {}, {}, ["image_url"])
    assert r["kind"] == "exact" and r["credits"] == 8.568 and r["discount_pct"] == 15.0


def test_rate_at_end_of_sentence_ignores_the_period():
    # Seedance 2.5 video-edit/extend: el precio cierra la frase («$0.01284.»); antes daba un 500.
    desc = (
        "Token-metered pricing. Billable video tokens = ceil((input video seconds + generated video seconds) × output"
        " width × output height × 24 fps / 1024). Video input is required. At 480p or 720p, each 1,000 video tokens"
        " cost $0.01284. Both input and generated video durations are billable."
    )
    args = {"duration": 5, "resolution": "480p", "aspect_ratio": "16:9", "video_url": "https://x/v.mp4"}
    r = approximate(desc, args, {"input_video_seconds": 5})
    assert "$0.01284/1K" in r["basis"] and r["usd"] > 0


FLARE = (
    "Per 1M tokens: text input $5, cached text input $1.25, text output $10; image input $8, cached image input"
    " $2, image output $30. Quality defaults to high. Final cost uses actual token usage."
)


def test_token_priced_image_is_quoted_high_from_quality_resolution_and_references():
    """Marketing Studio 2.5 Flare/Sunburst: se cotiza por lo alto (no se sabe el uso real hasta terminar)."""
    one_k = approximate(
        FLARE, {"prompt": "x", "quality": "medium", "resolution": "1k", "image_urls": ["a", "b"]}, {}
    )
    # 1.056 tokens de salida × $30/1M + 2 referencias × 600 × $8/1M + el prompt.
    assert round(one_k["usd"], 4) == round((1056 * 30 + 2 * 600 * 8 + 1 * 5) / 1e6, 4)
    assert "upper estimate" in one_k["basis"]
    default = approximate(FLARE, {"prompt": "x"}, {})  # alta y 2k por defecto
    assert round(default["usd"], 4) == round((4160 * 4 * 30 + 5) / 1e6, 4)
    # Calidades sin tabla no se inventan: quedan sin precio.
    assert approximate(FLARE, {"prompt": "x", "quality": "max"}, {})["usd"] is None


# Textos de /estimate a 2026-10-15 (Higgsfield cambió la redacción y añadió 1080p).
SEEDANCE_25 = (
    "For 16:9 video without video input, your request costs roughly $0.2056 per second of generated video at 480p,"
    " $0.4622 at 720p, and $1.1372 at 1080p. Each 1,000 video tokens costs $0.0214 at 480p or 720p and $0.0234 at"
    " 1080p. If video inputs are provided, the token rate is multiplied by 0.6: $0.01284 per 1,000 tokens at 480p or"
    " 720p and $0.01404 at 1080p. Both input and generated video durations are billable. Billable video tokens ="
    " ceil(output height × output width × (input video duration + generated video duration) × 24 / 1024)."
)
SEEDANCE_25_EDIT = (
    "Video input is required. Each 1,000 video tokens costs $0.01284 at 480p or 720p and $0.01404 at 1080p (0.6× the"
    " no-video-input rate). Billable video tokens = ceil(output height × output width × (input video duration +"
    " generated video duration) × 24 / 1024)."
)
GENJUTSU = (
    "Per-second pricing. Each second of input video costs $0.318 at 480p, $0.681 at 720p, $1.632 at 1080p. Input"
    " duration is rounded up to the nearest whole second. Rates shown are before any applicable customer discount."
)
RESTYLE = "Roughly costs $0.318 per second at 480p, $0.681 per second at 720p, or $1.632 per second at 1080p."
WAN3_R2V = (
    "Priced per total video second: 480p $0.05/s, 720p $0.10/s, 1080p $0.20/s. Total billable duration = output"
    " video duration + the sum of all input reference video durations."
)
VIDEO = {"video_url": "https://x/v.mp4"}


def test_seedance_25_rates_by_resolution_and_video_input():
    t2v = approximate(SEEDANCE_25, {"duration": 5, "resolution": "720p", "aspect_ratio": "16:9"}, {})
    assert round(t2v["usd"], 4) == 2.3112  # = 5 s × $0.4622/s publicado
    hd = approximate(SEEDANCE_25, {"duration": 5, "resolution": "1080p", "aspect_ratio": "16:9"}, {})
    assert "$0.0234/1K" in hd["basis"]
    refs = {"duration": 5, "resolution": "720p", "aspect_ratio": "16:9", "video_urls": ["https://x/v.mp4"]}
    assert approximate(SEEDANCE_25, refs, {})["missing"] == ["input video duration"]
    with_video = approximate(SEEDANCE_25, refs, {"input_video_seconds": 5})
    assert "$0.01284/1K" in with_video["basis"] and "10s" in with_video["basis"]
    edit = approximate(SEEDANCE_25_EDIT, {"duration": 5, "resolution": "1080p", "aspect_ratio": "16:9", **VIDEO},
                       {"input_video_seconds": 5})  # fmt: skip
    assert "$0.01404/1K" in edit["basis"]


def test_input_second_pricing_uses_the_rate_of_the_requested_resolution():
    # Antes, todo lo que no fuera 720p salía a la tarifa de 480p: 1080p se cotizaba 5 veces por debajo.
    hint = {"input_video_seconds": 4.2}
    assert approximate(GENJUTSU, {"resolution": "1080p", **VIDEO}, hint)["usd"] == 5 * 1.632
    assert approximate(GENJUTSU, {"resolution": "480p", **VIDEO}, hint)["usd"] == 5 * 0.318
    assert (
        approximate(INPUT_SECOND, {"resolution": "1080p", **VIDEO}, hint)["usd"] is None
    )  # sin tarifa publicada
    # El texto puede terminar en «1080p.» sin espacio detrás.
    assert approximate(GENJUTSU.split(" Input")[0], {"resolution": "720p", **VIDEO}, hint)["usd"] == 5 * 0.681


RS = "higgsfield/genjutsu/restyle/v1.0"


def test_restyle_bills_the_source_seconds_trimmed_to_30():
    assert approximate(RESTYLE, {"resolution": "720p", **VIDEO}, {}, RS)["missing"] == [
        "input video duration"
    ]
    assert (
        approximate(RESTYLE, {"resolution": "720p", **VIDEO}, {"input_video_seconds": 8.1}, RS)["usd"]
        == 9 * 0.681
    )
    assert (
        approximate(RESTYLE, {"resolution": "1080p", **VIDEO}, {"input_video_seconds": 45}, RS)["usd"]
        == 30 * 1.632
    )
    # El recorte a 30 s es de Restyle: otro modelo con un texto parecido no lo hereda.
    assert approximate(RESTYLE, {"resolution": "720p", **VIDEO}, {"input_video_seconds": 45})["usd"] is None


def test_wan3_reference_bills_output_plus_input_videos():
    assert approximate(WAN3_R2V, {"duration": 5, "resolution": "720p"}, {})["usd"] == 0.5
    refs = {"duration": 5, "resolution": "1080p", "video_urls": ["https://x/v.mp4"]}
    assert approximate(WAN3_R2V, refs, {})["missing"] == ["input video duration"]
    assert approximate(WAN3_R2V, refs, {"input_video_seconds": 3})["usd"] == 8 * 0.2


def test_ads_studio_is_quoted_high_per_image_times_the_batch():
    # 2k y calidad alta fijas, como Marketing Studio; el ≈$0.084 de la documentación es un ejemplo, no un tope.
    one = approximate(FLARE, {"prompt": "x"}, {}, "higgsfield/ads-studio/v1.0")
    three = approximate(
        FLARE, {"prompt": "x", "batch_size": 3, "image_urls": ["a"]}, {}, "higgsfield/ads-studio/v1.0"
    )
    assert round(one["usd"], 4) == round((4160 * 4 * 30 + 5) / 1e6, 4)
    assert round(three["usd"], 4) == round(3 * (4160 * 4 * 30 + 600 * 8 + 5) / 1e6, 4)
    assert three["basis"].startswith("3 images × ")


def test_edit_without_duration_bills_an_output_as_long_as_the_input():
    # Seedance 2.5 video-edit no tiene duration: la salida dura lo que la entrada (15 s + 15 s = 30 s).
    args = {"resolution": "720p", "aspect_ratio": "16:9", **VIDEO}
    r = approximate(SEEDANCE_25_EDIT, args, {"input_video_seconds": 15}, output_follows_input=True)
    assert "30s × 1280×720" in r["basis"] and r["missing"] == []
    assert approximate(SEEDANCE_25_EDIT, args, {}, output_follows_input=True)["missing"] == [
        "input video duration"
    ]


def test_placeholders_follow_nested_conditions_and_fill_the_restyle_preset():
    # Seedance 2.5 reference-to-video: imágenes, si no videos, si no audios.
    nested = {"if": {"required": ["image_urls"]},
              "else": {"if": {"required": ["video_urls"]}, "else": {"required": ["audio_urls"]}},
              "properties": {"image_urls": {"type": "array"}, "video_urls": {"type": "array"},
                             "audio_urls": {"type": "array"}}}  # fmt: skip
    assert fill_placeholders(nested, {})[1] == ["audio_urls"]
    assert fill_placeholders(nested, {"video_urls": ["https://x/v.mp4"]})[1] == []
    restyle = {"required": ["video_url", "preset_id"],
               "properties": {"video_url": {"type": "string"}, "preset_id": {"type": "string", "format": "uuid"}}}  # fmt: skip
    filled, added = fill_placeholders(restyle, {})
    assert added == ["preset_id", "video_url"] and len(filled["preset_id"]) == 36


KLING4 = (
    "Without input video: 720p $0.157/s, 1080p $0.235/s, charged on output duration. With input video: 720p"
    " $0.094/s, 1080p $0.141/s, charged on output duration + max(total input video duration, output duration)."
    " Input duration includes video elements and explicit videos after the 30-second trim."
)
GENJUTSU_LIGHT = (
    "Priced per total second by resolution: 480p $0.05, 720p $0.10, or 1080p $0.20. Rates shown are before any"
    " applicable customer discount. Billable seconds = output duration + the sum of input reference video durations."
    " Input video durations are measured during preprocessing; without video references, only output duration is"
    " billed. Genjutsu Light trims the source to 15 seconds; output duration is rounded up to whole seconds before"
    " billing."
)


def test_kling4_charges_output_alone_or_plus_the_longer_of_input_and_output():
    assert round(approximate(KLING4, {"duration": 10, "resolution": "1080p"}, {})["usd"], 3) == 2.35
    edit = {"duration": 5, "resolution": "720p", "video_url": "https://x/v.mp4"}
    # Video de 12 s y salida de 5 s: 5 + max(12, 5) = 17 s a la tarifa con video.
    assert round(approximate(KLING4, edit, {"input_video_seconds": 12})["usd"], 3) == round(17 * 0.094, 3)
    assert approximate(KLING4, edit, {})["missing"] == ["input video duration"]


def test_genjutsu_light_bills_output_trimmed_to_15s_plus_input():
    args = {"resolution": "480p", "video_url": "https://x/v.mp4", "image_urls": ["https://x/a.png"]}
    assert approximate(GENJUTSU_LIGHT, args, {})["usd"] is None
    assert approximate(GENJUTSU_LIGHT, args, {"input_video_seconds": 8.2})["usd"] == (9 + 8.2) * 0.05
    assert approximate(GENJUTSU_LIGHT, args, {"input_video_seconds": 20})["usd"] == (15 + 20) * 0.05


def test_quote_prices_text_formulas_with_schema_defaults():
    import asyncio

    from hf_studio.catalog import get_catalog
    from hf_studio.pricing import quote

    class FakeHF:
        async def estimate(self, model, args):
            return {"type": "description", "pricing_description": KLING4}

    catalog = get_catalog()
    model = catalog.get("kling-video/v4.0/reference-to-video")
    r = asyncio.run(
        quote(FakeHF(), catalog, model, {"prompt": "x @image_1", "image_urls": ["https://x/a.png"]}, {})
    )
    # Sin duración ni resolución, Kling 4.0 hace 10 s en 1080p.
    assert round(r["usd"], 3) == 2.35 and "1080p" in r["basis"]


def test_kling4_does_not_cap_the_sum_of_input_videos():
    # Dos referencias de 20 s: el recorte a 30 s es por video, así que se cobran los 40 s.
    args = {"duration": 10, "resolution": "1080p", "video_urls": ["https://x/a.mp4", "https://x/b.mp4"]}
    r = approximate(KLING4, args, {"input_video_seconds": 40})
    assert round(r["usd"], 3) == round(50 * 0.141, 3)


def test_ai_influencer_schema_keeps_animal_only_fields_off_humans():
    from hf_studio.catalog import get_catalog

    catalog = get_catalog()
    model = "higgsfield/ai-influencer"
    assert catalog.validate(model, {"tier": "freak", "selection": {"gender": ["male"]}, "seed": 42}) == []
    assert catalog.validate(model, {"tier": "normal", "variation_index": 1})
    assert catalog.validate(model, {"body_color": "#abcdef"})  # sin tier es normal
    assert catalog.validate(model, {"tier": "cats", "pinned_species": "beetle"})
    assert catalog.validate(model, {"tier": "cats", "variation_index": 3, "body_color": "#abcdef"}) == []
    assert catalog.validate(model, {"tier": "insects", "pinned_species": "beetle"}) == []


# Textos de /estimate a 2026-11-11.
KLING4_NOV = (
    "Standard self-serve rates in USD per second of generated video.\n\n- Without video input: 720p: $0.1257; 1080p:"
    " $0.1879.\n- With video input: 720p: $0.1544; 1080p: $0.2336.\n\nTotal price = selected rate × output duration in"
    " seconds. Input video duration is not added to the billed duration. Video input includes video-based elements."
)
KLING4_FLASH_REFS = (
    "720p: without input video, $0.094 per output second. With input video, $0.063 per billable second. Billable"
    " duration = output duration + max(total input video duration, output duration). Explicit clips longer than 20"
    " seconds are trimmed before measurement."
)
KLING4_FLASH_EDIT = (
    "720p: $0.063 per billable second. Billable duration = output duration + max(total input video duration, output"
    " duration). Total input duration includes the base video and video references; explicit clips longer than 20"
    " seconds are trimmed before measurement."
)


def test_kling4_november_rates_bill_only_the_output():
    assert round(approximate(KLING4_NOV, {"duration": 10, "resolution": "1080p"}, {})["usd"], 4) == 1.879
    edit = {"duration": 5, "resolution": "720p", "video_url": "https://x/v.mp4"}
    r = approximate(KLING4_NOV, edit, {"input_video_seconds": 12})
    assert round(r["usd"], 4) == round(5 * 0.1544, 4) and r["missing"] == []


def test_kling4_flash_bills_output_plus_the_longer_of_input_and_output():
    assert round(approximate(KLING4_FLASH_REFS, {"duration": 10}, {})["usd"], 3) == 0.94
    refs = {"duration": 10, "video_urls": ["https://x/a.mp4"]}
    assert round(approximate(KLING4_FLASH_REFS, refs, {"input_video_seconds": 8})["usd"], 3) == round(
        20 * 0.063, 3
    )
    edit = {"duration": 5, "video_url": "https://x/v.mp4"}
    assert round(approximate(KLING4_FLASH_EDIT, edit, {"input_video_seconds": 12})["usd"], 3) == round(
        17 * 0.063, 3
    )
    assert approximate(KLING4_FLASH_EDIT, edit, {})["missing"] == ["input video duration"]
    assert approximate(KLING4_FLASH_REFS, {"duration": 10, "resolution": "1080p"}, {})["usd"] is None


H3_LITE = (
    "480P: $0.025 per second of output video and prepared input video. 768P: $0.04 per second of output video and "
    "prepared input video. The first 5 reference images are included; each additional image costs $0.02. Audio "
    "references have no separate charge. Total = (output seconds + prepared input-video seconds) × the selected "
    "per-second rate + additional-image charges. Input-video duration is measured after preprocessing, which may "
    "trim or extend the clips."
)


def test_minimax_h3_lite_references_add_input_seconds_and_extra_images():
    """MiniMax H3 Lite/Highspeed reference-to-video (2026-11): salida + video preparado (tope 14,8 s) + imágenes extra."""
    images = {"image_urls": ["https://x/a.png"] * 7, "duration": 5, "resolution": "768P"}
    assert approximate(H3_LITE, images, {})["usd"] == 5 * 0.04 + 2 * 0.02
    video = {"video_urls": ["https://x/a.mp4"], "duration": 10, "resolution": "480P"}
    assert approximate(H3_LITE, video, {})["missing"] == ["input video duration"]
    assert approximate(H3_LITE, video, {"input_video_seconds": 4})["usd"] == (10 + 4) * 0.025
    assert approximate(H3_LITE, video, {"input_video_seconds": 30})["usd"] == (10 + 14.8) * 0.025


def test_placeholders_fill_an_empty_required_list_of_an_if_branch():
    """MiniMax H3 Lite: el `if` exige una lista no vacía; una lista vacía cuenta como ausente al cotizar."""
    from hf_studio.catalog import get_catalog

    schema = get_catalog().get("minimax/h3-lite/reference-to-video")["input_schema"]
    for args in ({"prompt": "x", "image_urls": []}, {"prompt": "x", "video_urls": []}, {"prompt": "x"}):
        filled, added = fill_placeholders(schema, args)
        assert added and get_catalog().validate("minimax/h3-lite/reference-to-video", filled) == []
    real = {"prompt": "x", "image_urls": ["https://x/a.png"], "video_urls": []}
    assert fill_placeholders(schema, real) == (real, [])


def test_rates_per_video_second_with_4k_and_hdr():
    """Texto de Higgsfield desde 2026-11-24 (Seedance 2.5 y Kling 4.0), con 4K y el recargo HDR."""
    import pytest

    from hf_studio.pricing import approximate

    kling = (
        "Standard self-serve rates in USD per video second: 720p: $0.1257; 1080p: $0.1879; 4K: $0.549. Total price "
        "= selected rate × output duration in seconds.\n\nHDR adds $0.047 per second of output video at 1080p or "
        "$0.078 at 4K, after base-price discounts, including fixed-price agreements. SDR has no additional charge."
    )
    assert approximate(kling, {"duration": 5, "resolution": "1080p"}, {})["usd"] == pytest.approx(0.9395)
    hdr = approximate(kling, {"duration": 5, "resolution": "4k", "dynamic_range": "hdr"}, {})
    assert hdr["usd"] == pytest.approx(5 * (0.549 + 0.078))
    assert (
        approximate(kling, {"duration": 5, "resolution": "720p", "dynamic_range": "hdr"}, {})["usd"] is None
    )
    refs = (
        "Standard self-serve rates in USD per second of generated video.\n\n- Without video input: 480p: $0.1177; "
        "720p: $0.2647; 1080p: $0.6518.\n- With video input: 480p: $0.1387; 720p: $0.3264; 1080p: $0.7858.\n\n"
        "Total price = selected rate × output duration in seconds."
    )
    with_video = approximate(refs, {"duration": 5, "resolution": "720p", "video_urls": ["v"]}, {})
    assert with_video["usd"] == pytest.approx(5 * 0.3264)


def test_flat_rate_per_requested_second():
    """MAGI-2 (Higgsfield, 2026-11-24): una sola tarifa por segundo pedido, con el audio incluido."""
    import pytest

    from hf_studio.pricing import approximate

    text = "USD 0.08/sec. 1 concurrent generation per account across all MAGI-2 modes. Contact sales to increase the limit."
    assert approximate(text, {"duration": 30}, {})["usd"] == pytest.approx(2.4)
    assert approximate(text, {}, {})["usd"] == pytest.approx(0.4)  # 5 s por omisión


HAPPY_WAN = (
    "USD per second by resolution: 480p $0.05; 720p $0.10; 1080p $0.20. Price = (total measured input video seconds "
    "+ output seconds) × rate. Output seconds equal the requested duration."
)
HAPPY_WAN_PRIME = (
    "USD per second by resolution (480p / 720p / 1080p): input video $0.0408 / $0.084 / $0.168; output video $0.068 / "
    "$0.14 / $0.28. Price = total measured input video seconds × input rate + output seconds × output rate. Output "
    "seconds equal the requested duration."
)


def test_happy_wan_bills_output_plus_input_video_seconds():
    """HappyWan (Higgsfield, 2026-12-08): los ejemplos de su documentación."""
    assert approximate(HAPPY_WAN, {"duration": 5, "resolution": "480p"}, {})["usd"] == 0.25
    refs = {"duration": 5, "resolution": "480p", "video_urls": ["https://x/a.mp4"]}
    assert approximate(HAPPY_WAN, refs, {})["missing"] == ["input video duration"]
    assert approximate(HAPPY_WAN, refs, {"input_video_seconds": 10})["usd"] == 0.75
    # Imágenes y audios de referencia no suman segundos de entrada.
    assert (
        approximate(HAPPY_WAN, {"duration": 5, "resolution": "1080p", "audio_urls": ["a"]}, {})["usd"] == 1.0
    )


def test_happy_wan_prime_has_separate_input_and_output_rates():
    edit = {"resolution": "480p", "video_url": "https://x/a.mp4"}
    quoted = approximate(HAPPY_WAN_PRIME, edit, {"input_video_seconds": 10}, output_follows_input=True)
    assert round(quoted["usd"], 4) == 1.088  # 10 s × 0,0408 + 10 s × 0,068
    assert round(approximate(HAPPY_WAN_PRIME, {"duration": 5, "resolution": "720p"}, {})["usd"], 4) == 0.7
    extend = {"duration": 5, "resolution": "1080p", "video_url": "https://x/a.mp4"}
    assert round(approximate(HAPPY_WAN_PRIME, extend, {"input_video_seconds": 8})["usd"], 4) == round(
        8 * 0.168 + 5 * 0.28, 4
    )


def test_happy_wan_placeholders_follow_negated_conditions():
    """Sus esquemas dicen «si no hay image_url, end_image_url» y «si no hay imágenes ni videos, audios»."""
    from hf_studio.catalog import get_catalog

    catalog = get_catalog()
    for model_id, args, expected in (
        ("alibaba/happy-wan/image-to-video", {"prompt": "x"}, ["end_image_url"]),
        ("alibaba/happy-wan/image-to-video", {"prompt": "x", "image_url": "https://x/a.png"}, []),
        ("alibaba/happy-wan/reference-to-video", {"prompt": "x"}, ["audio_urls"]),
        ("alibaba/happy-wan/reference-to-video", {"prompt": "x", "video_urls": ["https://x/a.mp4"]}, []),
        ("alibaba/happy-wan-prime/video-edit", {"prompt": "x"}, ["video_url"]),
    ):
        filled, added = fill_placeholders(catalog.get(model_id)["input_schema"], args)
        assert added == expected
        assert catalog.validate(model_id, filled) == []


# Textos de /estimate a 2026-12-18: Higgsfield reescribió los de Kling 2.5 a 3.0, Motion Control, Genjutsu y PixVerse.
BILLED_SOURCE = (
    "Standard self-serve rates in USD per video second: {rates}. Billed duration is the {which} video duration rounded"
    " {how} whole second{cap}. Total price = selected rate × billed duration in seconds."
)
SOUND_RATES = (
    "Standard self-serve rates in USD per second of output video at 1080p: audio off (sound=off): $0.0962; audio on"
    " (sound=on): $0.1443. Total price = selected rate × output duration in seconds. For explicit multi-shot requests,"
    " output duration is the sum of the shot durations. Applicable customer discounts are reflected in the pricing API."
)
PIXVERSE = (
    "Standard self-serve rates in USD per second of output video, before applicable customer discounts:\n\n"
    "| Resolution | Audio off | Audio on |\n| --- | --- | --- |\n| 360p | $0.025 | $0.035 |\n| 720p | $0.045 | $0.060 |"
    "\n\nAudio is selected with generate_audio. Total price = selected rate × output duration in seconds."
)
KLING4_EDIT_DEC = (
    "Standard self-serve rates in USD. Video Edit requires input video.\n\n720p and 1080p are charged per second of"
    " output video: 720p: $0.1544; 1080p: $0.2336. Input video duration is not added to the billed duration at these"
    " resolutions.\n\n4K: $0.329 × (output duration + max(total input video duration, output duration)), in seconds."
    " Input video duration includes reference videos and video-based elements after the 30-second trim.\n\nHDR adds"
    " $0.047 per second of output video at 1080p or $0.078 at 4K, after base-price discounts, including fixed-price"
    " agreements. SDR has no additional charge."
)
HAPPYWAN_4K = (
    "USD per second by resolution (480p / 720p / 1080p): input video $0.0408 / $0.084 / $0.168; output video $0.068 /"
    " $0.14 / $0.28. Price = total measured input video seconds × input rate + output seconds × output rate. Output"
    " seconds equal the requested duration. 4K costs $0.279 per input video second plus $0.459 per SDR or $0.531 per"
    " HDR output second."
)


def test_models_billed_by_the_source_video_need_its_length():
    genjutsu = BILLED_SOURCE.format(
        rates="480p: $0.1540; 720p: $0.3446", which="source", how="up to a", cap=""
    )
    video = {"video_url": "https://x/v.mp4", "resolution": "720p"}
    assert approximate(genjutsu, video, {"input_video_seconds": 12.4})["usd"] == pytest.approx(13 * 0.3446)
    unknown = approximate(genjutsu, video, {})
    assert unknown["usd"] is None and unknown["missing"] == ["input video duration"]  # nunca 5 s supuestos

    motion = BILLED_SOURCE.format(
        rates="1080p: $0.0779", which="motion-reference", how="to the nearest", cap=""
    )
    only = {"video_url": "https://x/v.mp4"}  # sin campo `resolution`: la única tarifa publicada
    assert approximate(motion, only, {"input_video_seconds": 12.4})["usd"] == pytest.approx(12 * 0.0779)
    assert approximate(motion, only, {"input_video_seconds": 12.5})["usd"] == pytest.approx(13 * 0.0779)


def test_kling_o3_rate_follows_the_mode_and_its_cap():
    text = BILLED_SOURCE.format(
        rates="720p: $0.0945; 1080p: $0.1263",
        which="source",
        how="to the nearest",
        cap=", capped at 10 seconds",
    )
    video = {"video_urls": ["https://x/v.mp4"]}
    assert approximate(text, {**video, "mode": "pro"}, {"input_video_seconds": 8})["usd"] == pytest.approx(
        1.0104
    )
    assert approximate(text, {**video, "mode": "std"}, {"input_video_seconds": 25})["usd"] == pytest.approx(
        0.945
    )


def test_rates_with_and_without_sound():
    assert approximate(SOUND_RATES, {"duration": 10, "sound": "on"}, {})["usd"] == pytest.approx(1.443)
    assert approximate(SOUND_RATES, {"duration": 10, "sound": "off"}, {})["usd"] == pytest.approx(0.962)
    shots = {"duration": 5, "multi_shots": True, "multi_prompt": [{"duration": 3}, {"duration": 6}]}
    assert approximate(SOUND_RATES, shots, {})["usd"] == pytest.approx(9 * 0.1443)
    clip = {"duration": 5, "resolution": "720p"}
    assert approximate(PIXVERSE, {**clip, "generate_audio": True}, {})["usd"] == pytest.approx(0.30)
    assert approximate(PIXVERSE, {**clip, "generate_audio": False}, {})["usd"] == pytest.approx(0.225)


def test_kling4_edit_bills_the_input_only_at_4k():
    edit = {"duration": 10, "video_url": "https://x/v.mp4"}
    hints = {"input_video_seconds": 3}
    assert approximate(KLING4_EDIT_DEC, {**edit, "resolution": "1080p"}, hints)["usd"] == pytest.approx(2.336)
    assert approximate(KLING4_EDIT_DEC, {**edit, "resolution": "4k"}, hints)["usd"] == pytest.approx(6.58)
    hdr = approximate(KLING4_EDIT_DEC, {**edit, "resolution": "4k", "dynamic_range": "hdr"}, hints)
    assert hdr["usd"] == pytest.approx(7.36)
    assert approximate(KLING4_EDIT_DEC, {**edit, "resolution": "4k"}, {})["usd"] is None


def test_genjutsu_light_bills_only_the_output_and_happywan_prime_has_4k():
    light = "Price per second (output): 480p — $0.0739; 720p — $0.1471; 1080p — $0.2936."
    video = {"video_url": "https://x/v.mp4", "resolution": "1080p"}
    assert approximate(light, video, {"input_video_seconds": 8.2})["usd"] == pytest.approx(9 * 0.2936)
    assert approximate(light, video, {"input_video_seconds": 40})["usd"] == pytest.approx(15 * 0.2936)
    uhd = {"duration": 5, "resolution": "4k"}
    assert approximate(HAPPYWAN_4K, uhd, {})["usd"] == pytest.approx(5 * 0.459)
    assert approximate(HAPPYWAN_4K, {**uhd, "dynamic_range": "hdr"}, {})["usd"] == pytest.approx(5 * 0.531)
    extend = {**uhd, "video_url": "https://x/v.mp4"}
    assert approximate(HAPPYWAN_4K, extend, {"input_video_seconds": 10})["usd"] == pytest.approx(2.295 + 2.79)
