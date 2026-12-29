"""Proveedor fal.ai (`providers/fal.py`) y sus modelos 3D (`store/three_d.py`). Servidores falsos con
httpx.MockTransport: nada sale a la red ni gasta saldo."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import update

from hf_studio.api import create_app
from hf_studio.config import Settings
from hf_studio.db import ApiClient, Job, hash_token, utcnow
from hf_studio.media_host import MediaHost
from hf_studio.providers import ProviderError
from hf_studio.providers.fal import FalProvider, extract_outputs
from tests.test_routes import _prices, route_of, sample

QUEUE = "https://queue.fal.run"
TRELLIS = "microsoft/trellis-2/image-to-3d"
GLB = "https://v3b.fal.media/files/b/x/model.glb"
PREVIEW = "https://v3b.fal.media/files/b/x/preview.png"


class FakeFal:
    """Cola, API de plataforma, subida y CDN de fal en un solo manejador."""

    def __init__(self):
        self.sent: list[tuple[str, dict, dict]] = []  # (endpoint, cuerpo, query)
        self.status = "IN_QUEUE"
        self.status_error: str | None = None
        self.result: tuple[int, dict] = (
            200,
            {"model_glb": {"url": GLB, "content_type": "model/gltf-binary"}},
        )
        self.unit_price = {"fal-ai/trellis-2": 0.25}
        self.price_calls = self.price_limits = 0  # consultas de precios, y cuántas responden 429
        self.no_price: set[str] = set()  # endpoints a los que /models/pricing responde 404 (y al lote entero)
        self.billing: tuple[int, dict] = (
            200,
            {"username": "me", "credits": {"current_balance": 12.5, "currency": "USD"}},
        )
        self.uploads: list[bytes] = []
        self.canceled = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        assert request.headers.get("authorization", "").startswith("Key ") or request.url.host.endswith(
            ("fal.media", "storage.test")
        )
        if request.url.host == "api.fal.ai":
            if request.url.path == "/v1/models/pricing":
                ids = request.url.params["endpoint_id"].split(",")
                self.price_calls += 1
                if self.price_limits:
                    self.price_limits -= 1
                    return httpx.Response(429, headers={"retry-after": "35"}, json={})
                if self.no_price & set(ids):
                    return httpx.Response(404, json={"detail": "Not found"})
                prices = [{"endpoint_id": e, "unit_price": self.unit_price[e], "unit": "generation", "currency": "USD"}
                          for e in ids if e in self.unit_price]  # fmt: skip
                if request.headers["authorization"] == "Key bad":
                    return httpx.Response(401, json={"detail": "Invalid key"})
                return httpx.Response(200, json={"prices": prices, "has_more": False, "next_cursor": None})
            if request.url.path == "/v1/account/billing":
                return httpx.Response(self.billing[0], json=self.billing[1])
        if request.url.host == "rest.fal.ai":
            assert json.loads(request.headers["x-fal-object-lifecycle"]) == {
                "expiration_duration_seconds": 604800
            }
            body = json.loads(request.content)
            return httpx.Response(200, json={"upload_url": "https://storage.test/put/1",
                                             "file_url": f"https://v3b.fal.media/files/up/{body['file_name']}"})  # fmt: skip
        if request.url.host == "storage.test":
            assert request.method == "PUT"
            self.uploads.append(request.content)
            return httpx.Response(200)
        if request.url.host == "v3b.fal.media":
            if "/files/up/" in url and self.uploads:  # lo que se subió (el cotizador lo mide)
                return httpx.Response(200, content=self.uploads[-1])
            kind = "model/gltf-binary" if url.endswith(".glb") else "image/png"
            return httpx.Response(200, content=b"glTF-bytes", headers={"content-type": kind})
        assert request.url.host == "queue.fal.run", url
        base = f"{QUEUE}/fal-ai/trellis-2/requests/req-1"
        if request.method == "POST":
            self.sent.append(
                (request.url.path.lstrip("/"), json.loads(request.content), dict(request.url.params))
            )
            return httpx.Response(200, json={"request_id": "req-1", "status": "IN_QUEUE", "response_url": base,
                                             "status_url": f"{base}/status", "cancel_url": f"{base}/cancel"})  # fmt: skip
        if url == f"{base}/status":
            body = {"status": self.status, "request_id": "req-1", "response_url": base}
            if self.status_error:
                body.update(error=self.status_error, error_type="runner_server_error")
            return httpx.Response(200, json=body)
        if url == f"{base}/cancel":
            self.canceled = True
            return httpx.Response(202, json={"status": "CANCELLATION_REQUESTED"})
        if url == base:
            return httpx.Response(self.result[0], json=self.result[1])
        return httpx.Response(404, json={"detail": "not found"})


def provider(fake: FakeFal, key: str = "fal-key") -> FalProvider:
    return FalProvider(Settings(_env_file=None, provider_keys={"FAL_KEY": key}), httpx.MockTransport(fake))


# --- Proveedor -----------------------------------------------------------------------------------------------------


async def test_the_key_is_checked_for_free_and_reports_the_balance():
    fake = FakeFal()
    good, bad = provider(fake), provider(fake, "bad")
    try:
        assert (await good.check_key()).valid and (await good.check_key()).balance_usd == 12.5
        assert (await bad.check_key()).valid is False
        fake.billing = (403, {"detail": "Missing permission billing:usage:read"})  # clave de tipo «API»
        check = await good.check_key()
        assert check.valid and check.balance_usd is None
    finally:
        await good.aclose()
        await bad.aclose()


async def test_a_job_is_queued_polled_and_its_mesh_comes_first():
    fake = FakeFal()
    p = provider(fake)
    try:
        sent = await p.submit_job(
            "fal-ai/trellis-2", {"image_url": "https://x/a.png"}, "https://me/hook?token=t"
        )
        assert sent.request_id == "req-1" and sent.status_url.endswith("/status")
        assert fake.sent[0] == ("fal-ai/trellis-2", {"image_url": "https://x/a.png"},
                                {"fal_webhook": "https://me/hook?token=t"})  # fmt: skip
        assert (await p.poll_job("req-1", sent.status_url)).status == "queued"
        fake.status = "IN_PROGRESS"
        assert (await p.poll_job("req-1", sent.status_url)).status == "in_progress"
        fake.status = "COMPLETED"
        done = await p.poll_job("req-1", sent.status_url)
        assert done.status == "completed" and done.outputs == [
            {"kind": "3d", "url": GLB, "content_type": "model/gltf-binary"}
        ]
        await p.cancel_job("req-1", sent.cancel_url)
        assert fake.canceled
    finally:
        await p.aclose()


async def test_failures_end_the_job_without_retrying():
    fake = FakeFal()
    p = provider(fake)
    status_url = f"{QUEUE}/fal-ai/trellis-2/requests/req-1/status"
    fake.status = "COMPLETED"
    try:
        fake.result = (
            422,
            {"detail": [{"loc": ["body", "image_url"], "msg": "Could not load the image", "type": "x"}]},
        )
        failed = await p.poll_job("req-1", status_url)
        assert failed.status == "failed" and failed.error == "image_url: Could not load the image"
        fake.result = (422, {"detail": [{"loc": ["body"], "msg": "Content policy violation", "type": "x"}]})
        assert (await p.poll_job("req-1", status_url)).status == "nsfw"
        fake.status_error = "Runner crashed"
        assert (await p.poll_job("req-1", status_url)).error == "Runner crashed"
        with pytest.raises(ProviderError) as err:
            await p.poll_job("req-1", "https://evil.test/steal")  # solo se siguen URLs de la cola de fal
        assert err.value.kind == "not_found"
    finally:
        await p.aclose()


async def test_submission_errors_are_classified():
    def answer(status: int, detail: str):
        return lambda request: httpx.Response(status, json={"detail": detail})

    cases = [(401, "No such key", "auth"), (403, "Exhausted balance. Top up at fal.ai/dashboard/billing", "credits"),
             (404, "App not found", "not_found"), (500, "Internal error", "ambiguous")]  # fmt: skip
    for status, detail, kind in cases:
        p = FalProvider(Settings(_env_file=None, provider_keys={"FAL_KEY": "k"}),
                        httpx.MockTransport(answer(status, detail)))  # fmt: skip
        try:
            with pytest.raises(ProviderError) as err:
                await p.submit_job("fal-ai/trellis-2", {"image_url": "https://x/a.png"})
            assert err.value.kind == kind, (status, err.value.kind)
        finally:
            await p.aclose()


def test_one_mesh_and_its_preview_are_kept_from_a_hunyuan_result():
    result = {
        "model_glb": {"url": GLB, "content_type": "model/gltf-binary"},
        "thumbnail": {"url": PREVIEW, "content_type": "image/png"},
        "model_urls": {"glb": {"url": GLB, "content_type": "model/gltf-binary"},
                       "obj": {"url": "https://v3b.fal.media/files/b/x/model.obj", "content_type": "model/obj"}},
        "seed": 7,
    }  # fmt: skip
    assert extract_outputs(result) == [
        {"kind": "3d", "url": GLB, "content_type": "model/gltf-binary"},
        {"kind": "image", "url": PREVIEW, "content_type": "image/png", "preview": True},
    ]
    fbx = {"model_mesh": {"url": "https://v3b.fal.media/m.fbx", "content_type": "application/octet-stream"}}
    assert extract_outputs(fbx)[0]["kind"] == "3d"  # Tripo con malla de cuadriláteros


async def test_fal_hosts_input_files_for_a_week():
    fake = FakeFal()
    found = {"fal": provider(fake)}
    try:
        url = await MediaHost(found).upload(b"\x89PNG....", "image/png")
    finally:
        await found["fal"].aclose()
    assert url.startswith("https://v3b.fal.media/files/up/") and url.endswith(".png")
    assert url.reuse_for == timedelta(days=5) and fake.uploads == [b"\x89PNG...."]


async def test_the_price_table_holds_every_endpoint_we_route():
    fake = FakeFal()
    fake.unit_price = {e: 0.3 for e in ("fal-ai/trellis-2", "fal-ai/hunyuan-3d/v3.1/pro/image-to-3d",
                                        "fal-ai/hunyuan3d-v3/text-to-3d", "tripo3d/h3.1/image-to-3d")}  # fmt: skip
    p = provider(fake)
    try:
        assert set(await p.fetch_prices()) == set(fake.unit_price)
    finally:
        await p.aclose()


# --- Precios de los modelos 3D ---------------------------------------------------------------------------------------


def test_3d_prices_follow_each_model_page():
    prices = _prices("fal")
    trellis = route_of("fal", TRELLIS)
    assert [trellis.price({**sample(TRELLIS), "resolution": r}, {}, prices) for r in (512, 1024, 1536)] == [
        0.25,
        0.3,
        0.35,
    ]
    hunyuan = "tencent/hunyuan3d-3.1/image-to-3d"
    route = route_of("fal", hunyuan)
    base = {"image_url": "https://x/a.png", "generate_type": "Normal", "enable_pbr": False}
    assert route.price(base, {}, prices) == 0.5
    assert route.price({**base, "enable_pbr": True, "back_image_url": "https://x/b.png"}, {}, prices) == 0.9
    assert (
        route.price({**base, "generate_type": "Geometry", "enable_pbr": True}, {}, prices) == 0.3
    )  # PBR no aplica
    assert route.translate(base)["input_image_url"] == "https://x/a.png"
    text = route_of("fal", "tencent/hunyuan3d-3/text-to-3d")
    assert (
        text.price({"prompt": "a chest", "generate_type": "Geometry", "face_count": 80000}, {}, prices) == 0.5
    )
    tripo = route_of("fal", "tripo/h3.1/image-to-3d")
    plain = {"image_url": "https://x/a.png", "texture": False, "pbr": False}
    assert tripo.price(plain, {}, prices) == 0.2
    assert tripo.price({**plain, "texture": True, "texture_quality": "detailed", "geometry_quality": "detailed",
                        "quad": True}, {}, prices) == 0.65  # fmt: skip
    assert tripo.translate({**plain, "seed": 3})["model_seed"] == 3
    tripo_text = route_of("fal", "tripo/h3.1/text-to-3d")
    words = {"prompt": "a chest", "texture": False, "pbr": False}
    assert tripo_text.price(words, {}, prices) == 0.1
    assert tripo_text.price({**words, "texture": True}, {}, prices) == 0.2
    assert tripo_text.price({**words, "texture": True, "texture_quality": "detailed"}, {}, prices) == 0.3
    assert tripo_text.translate({**words, "seed": 5})["model_seed"] == 5
    meshy = route_of("fal", "meshy/v7.1/text-to-3d")
    assert meshy.price({"prompt": "a chest"}, {}, prices) == 1.2
    assert meshy.price({"prompt": "a chest", "mode": "preview"}, {}, prices) == 0.8
    assert (
        route_of("fal", "meshy/v7.1/image-to-3d").price(
            {"image_url": "https://x/a.png", "should_texture": False}, {}, prices
        )
        == 0.8
    )


def test_newest_3d_versions_price_and_translate():
    """Hunyuan3D 3.6, Tripo H3.5 y Meshy 7.1: lo más nuevo de fal a 2026-12, con su precio de página."""
    prices = _prices("fal")
    hy = route_of("fal", "tencent/hunyuan3d-3.6/image-to-3d")
    front = {"image_url": "https://x/a.png"}
    assert hy.price(front, {}, prices) == 1.3
    assert hy.price({**front, "generate_type": "Geometry"}, {}, prices) == 0.5
    views = {**front, "left_image_url": "https://x/l.png"}
    assert hy.price(views, {}, prices) == 1.7
    assert hy.price({**views, "texture_resolution": "8k"}, {}, prices) == 1.8
    assert hy.price({**views, "generate_type": "Geometry"}, {}, prices) == 0.5
    sent = hy.translate(views)
    assert sent["view_images"] == [{"view": "left", "image_url": "https://x/l.png"}]
    assert "left_image_url" not in sent
    assert "view_images" not in hy.translate(front)
    hy_text = route_of("fal", "tencent/hunyuan3d-3.6/text-to-3d")
    assert hy_text.price({"prompt": "a chest"}, {}, prices) == 1.4
    assert hy_text.price({"prompt": "a chest", "generate_type": "Geometry"}, {}, prices) == 0.6
    assert "style" not in hy_text.translate({"prompt": "a chest", "style": ""})
    assert hy_text.translate({"prompt": "a chest", "style": "cartoon"})["style"] == "cartoon"
    for model_id in ("tripo/h3.5/image-to-3d", "tripo/h3.5/text-to-3d"):
        tripo = route_of("fal", model_id)
        base = {"prompt": "a chest"} if "text" in model_id else front
        assert tripo.price(base, {}, prices) == 0.4
        assert tripo.price({**base, "texture": False, "pbr": False}, {}, prices) == 0.3
        assert (
            tripo.price({**base, "texture_quality": "extreme", "geometry_quality": "detailed"}, {}, prices)
            == 0.75
        )
        assert tripo.translate({**base, "seed": 9})["model_seed"] == 9


def test_ideogram_46_prices_per_image_and_quality():
    prices = _prices("fal")
    text = route_of("fal", "ideogram/v4.6/text-to-image")
    assert text.price({"prompt": "a sign"}, {}, prices) == 0.06
    assert text.price({"prompt": "a sign", "quality": "high", "num_images": 2}, {}, prices) == 0.2
    assert text.price({"prompt": "a sign", "quality": "very_low"}, {}, prices) == 0.008
    assert "background" not in text.translate({"prompt": "a sign", "background": ""})
    edit = route_of("fal", "ideogram/v4.6/edit")
    base = {"prompt": "red sign", "image_url": "https://x/a.png"}
    assert edit.price(base, {}, prices) == 0.2  # tamaño de origen desconocido: tarifa de más de 2K
    assert edit.price({**base, "edit_precision": "high", "quality": "high"}, {}, prices) == 0.22
    assert edit.price({**base, "quality": "very_low"}, {}, prices) == 0.008
    assert (
        route_of("fal", "ideogram/v4.6/text-to-image").price({"prompt": "x"}, {}, {"ideogram/v4.6": 0.07})
        is None
    )


def test_prices_accept_both_the_old_figure_and_the_billing_unit():
    """Desde 2026-12 la API de precios de fal da la unidad de facturación (0,05 en Trellis) y no el precio de la página."""
    for unit in (0.25, 0.05):
        assert route_of("fal", TRELLIS).price(sample(TRELLIS), {}, {"fal-ai/trellis-2": unit}) == 0.3
    from hf_studio.store.image_tools import fal_topaz_price

    for unit in (0.08, 0.01):
        prices = {"topaz/upscale/image/precision": unit}
        assert fal_topaz_price({"upscale_factor": 1}, {"input_image_pixels": 1000}, prices) == 0.08


def test_meshy_75_tripo_multiview_and_seed3d():
    prices = _prices("fal")
    image = {"image_url": "https://x/a.png"}
    meshy = route_of("fal", "meshy/v7.5/image-to-3d")
    assert meshy.price(image, {}, prices) == 1.2
    assert meshy.price({**image, "texture_resolution": "8k", "geometry_resolution": "4k"}, {}, prices) == 1.6
    assert meshy.price({**image, "should_texture": False, "texture_resolution": "8k"}, {}, prices) == 0.8
    assert "should_remesh" not in meshy.translate(sample("meshy/v7.5/image-to-3d"))
    assert meshy.translate({**image, "target_polycount": 5000})["should_remesh"] is True
    assert meshy.translate({**image, "topology": "quad"})["should_remesh"] is True
    text = route_of("fal", "meshy/v7.5/text-to-3d")
    assert text.price({"prompt": "a chest", "mode": "preview"}, {}, prices) == 0.8
    views = route_of("fal", "tripo/h3.5/multiview-to-3d")
    two = {**image, "left_image_url": "https://x/l.png"}
    assert views.price(two, {}, prices) == 0.4
    four = {"right_image_url": "https://x/r.png", "back_image_url": "https://x/b.png", **two}
    assert views.translate(four) == {"image_urls": [f"https://x/{v}.png" for v in "albr"]}
    with pytest.raises(ProviderError):  # sin la de atrás, la derecha ocuparía su lugar
        views.translate({**two, "right_image_url": "https://x/r.png"})
    seed = route_of("fal", "bytedance/seed3d-3/image-to-3d")
    assert seed.price(image, {}, prices) == 0.504
    assert seed.price({**image, "geometry_quality": "ultra", "texture_resolution": "8k"}, {}, prices) == 2.616
    assert seed.price({**image, "geometry_quality": "low", "texture": False}, {}, prices) == 0.168
    mesh = {
        "model_mesh": {"url": "https://v3b.fal.media/files/x/out.glb", "content_type": "model/gltf-binary"}
    }
    assert [o["kind"] for o in extract_outputs(mesh)] == ["3d"]


def test_an_unknown_fal_price_is_not_guessed():
    """Si fal cambió el precio (o la cuenta tiene otra tarifa), la cotización queda desconocida."""
    assert route_of("fal", TRELLIS).price(sample(TRELLIS), {}, {"fal-ai/trellis-2": 0.27}) is None
    assert route_of("fal", TRELLIS).price(sample(TRELLIS), {}, {}) is None


# --- De punta a punta: solo con la clave de fal -------------------------------------------------------------------


@pytest.fixture
async def studio(tmp_path):
    fake = FakeFal()
    settings = Settings(
        _env_file=None, hf_api_key="", provider_keys={"FAL_KEY": "fal-key", "APIMART_API_KEY": "", "KIE_API_KEY": ""},
        database_url=f"sqlite+aiosqlite:///{tmp_path}/f.db", storage_dir=tmp_path / "files", worker_enabled=False,
    )  # fmt: skip
    app = create_app(settings, transport=httpx.MockTransport(fake))
    async with app.router.lifespan_context(app):
        app.state.prices.store("fal", _prices("fal"))
        async with app.state.sessions() as s:
            s.add(ApiClient(name="agente", key_hash=hash_token("hfs_a"), key_prefix="hfs_a"))
            await s.commit()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t",
                                     headers={"Authorization": "Bearer hfs_a"}) as http:  # fmt: skip
            yield app, http, fake


async def tick(app):
    async with app.state.sessions() as s:
        await s.execute(update(Job).values(next_check_at=utcnow() - timedelta(seconds=1)))
        await s.commit()
    await app.state.worker.tick()


async def test_with_only_a_fal_key_an_image_becomes_a_downloaded_3d_model(studio):
    app, http, fake = studio
    up = await http.post(
        "/v1/uploads", files={"file": ("a.png", b"\x89PNG\r\n\x1a\n" + b"\0" * 32, "image/png")}
    )
    assert up.status_code == 201, up.text
    image = up.json()["url"]
    assert image.startswith("https://v3b.fal.media/files/up/")
    quote = (await http.post("/v1/estimate", json={"model": TRELLIS, "input": {"image_url": image}})).json()
    assert quote["provider"] == "fal" and quote["usd"] == 0.3 and quote["kind"] == "exact"
    job = (await http.post("/v1/generations", json={"model": TRELLIS, "input": {"image_url": image},
                                                    "max_usd": quote["usd"]})).json()  # fmt: skip
    await tick(app)
    endpoint, body, _ = fake.sent[0]
    assert endpoint == "fal-ai/trellis-2" and body["image_url"] == image and body["resolution"] == 1024
    fake.status = "COMPLETED"
    await tick(app)
    done = (await http.get(f"/v1/generations/{job['id']}")).json()
    assert done["status"] == "completed", done
    out = done["outputs"][0]
    assert out["kind"] == "3d" and out["url"] == GLB and out["file_url"]
    assert (await http.get(out["file_url"])).content == b"glTF-bytes"


# --- Topaz en fal: segunda ruta de KIE, cotizada con las medidas del archivo -------------------------------------


def _png(width: int, height: int) -> bytes:
    ihdr = width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00"
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + ihdr + b"\x00" * 16


def test_image_size_reads_png_jpeg_and_webp_headers():
    from hf_studio.media import image_size

    assert image_size(_png(4000, 3000)) == (4000, 3000)
    jpeg = b"\xff\xd8" + b"\xff\xe0\x00\x04\x00\x00" + b"\xff\xc0\x00\x11\x08" + (720).to_bytes(2, "big")
    jpeg += (1280).to_bytes(2, "big") + b"\x03" + b"\x00" * 9
    assert image_size(jpeg) == (1280, 720)
    vp8x = (
        b"RIFF\x00\x00\x00\x00WEBPVP8X"
        + b"\x00" * 8
        + (639).to_bytes(3, "little")
        + (479).to_bytes(3, "little")
    )
    assert image_size(vp8x) == (640, 480)
    assert image_size(b"not an image") is None


def test_fal_topaz_prices_follow_output_size_and_fps():
    from hf_studio.store import image_tools, video_tools

    prices = _prices("fal")
    hints = {
        "input_video_seconds": 10,
        "input_video_width": 1280,
        "input_video_height": 720,
        "input_video_fps": 30,
    }
    video = video_tools.fal_topaz_price
    assert video({"upscale_factor": 1}, hints, prices) == 0.1  # 720p: 0,01 USD/s
    assert video({"upscale_factor": 2}, hints, prices) == 0.8  # 1440p: 0,08 USD/s
    assert video({"upscale_factor": 1}, {**hints, "input_video_fps": 60}, prices) == 0.2  # 60 fps: el doble
    assert video({"upscale_factor": 1}, {"input_video_seconds": 10}, prices) == 1.6  # sin medidas: peor caso
    assert video({}, {}, prices) is None  # sin duración no hay precio
    image = image_tools.fal_topaz_price
    assert image({"upscale_factor": 2}, {"input_image_pixels": 4000 * 3000}, prices) == 0.16  # 48 MP
    assert image({"upscale_factor": 4}, {"input_image_pixels": 4000 * 3000}, prices) == 0.64  # 192 MP
    assert image({"upscale_factor": 1}, {"input_image_pixels": 1000}, prices) == 0.08
    assert image({"upscale_factor": 2}, {}, prices) is None  # sin medir, no se adivina
    route = route_of("fal", "topaz/video-upscale")
    assert route.translate({"video_url": "https://x/v.mp4", "upscale_factor": 4})["upscale_factor"] == 4.0


async def test_topaz_image_on_fal_is_quoted_from_the_measured_upload(studio):
    _, http, _ = studio
    up = await http.post("/v1/uploads", files={"file": ("big.png", _png(4000, 3000), "image/png")})
    assert up.status_code == 201, up.text
    body = {"model": "topaz/image-upscale", "input": {"image_url": up.json()["url"], "upscale_factor": 2}}
    quote = (await http.post("/v1/estimate", json=body)).json()
    assert quote["provider"] == "fal" and quote["usd"] == 0.16, quote
    # Una pista del cliente no baja el precio: las medidas solo las pone el servidor.
    cheat = (await http.post("/v1/estimate", json={**body, "hints": {"input_image_pixels": 1}})).json()
    assert cheat["usd"] == 0.16, cheat


@pytest.fixture
def clip(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    path = tmp_path / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=2",
         "-pix_fmt", "yuv420p", str(path)], check=True,
    )  # fmt: skip
    return path


async def test_topaz_video_on_fal_is_quoted_from_the_measured_video(studio, clip):
    _, http, _ = studio
    up = await http.post("/v1/uploads", files={"file": ("clip.mp4", clip.read_bytes(), "video/mp4")})
    assert up.status_code == 201, up.text
    body = {"model": "topaz/video-upscale", "input": {"video_url": up.json()["url"], "upscale_factor": 1}}
    quote = (await http.post("/v1/estimate", json=body)).json()
    assert quote["provider"] == "fal" and quote["usd"] == 0.02, quote  # 2 s a 720p y 30 fps
    # La UI manda la duración que midió el navegador: el tamaño y los fps los mide igual el servidor.
    ui = (await http.post("/v1/estimate", json={**body, "hints": {"input_video_seconds": 2}})).json()
    assert ui["usd"] == 0.02, ui
    cheat = {**body, "hints": {"input_video_height": 100, "input_video_width": 100, "input_video_fps": 1}}
    assert (await http.post("/v1/estimate", json=cheat)).json()["usd"] == 0.02


async def test_only_models_billed_by_size_download_a_video_whose_length_is_known(studio, clip, monkeypatch):
    """La UI manda la duración: un modelo que no cobra por tamaño no vuelve a descargar el video al cotizar."""
    import hf_studio.api as api_module

    _, http, _ = studio
    up = await http.post("/v1/uploads", files={"file": ("clip.mp4", clip.read_bytes(), "video/mp4")})
    probes = []
    real = api_module.local_video_probe

    async def counting(*args, **kwargs):
        probes.append(args[0])
        return await real(*args, **kwargs)

    monkeypatch.setattr(api_module, "local_video_probe", counting)
    video = up.json()["url"]
    other = {"model": "kie/video-upscale", "input": {"video_url": video}, "hints": {"input_video_seconds": 2}}
    await http.post("/v1/estimate", json=other)
    assert probes == []
    topaz = {
        "model": "topaz/video-upscale",
        "input": {"video_url": video},
        "hints": {"input_video_seconds": 2},
    }
    await http.post("/v1/estimate", json=topaz)
    assert probes == [video]


async def test_3d_is_a_valid_output_filter(studio):
    _, http, _ = studio
    found = await http.get("/v1/models", params={"output": "3d"})
    assert found.status_code == 200, found.text
    models = found.json()
    items = models["models"] if isinstance(models, dict) else models
    assert items and all(m["output"] == "3d" for m in items)
    rec = await http.get("/v1/recommend", params={"task": "un modelo 3D de una silla", "output": "3d"})
    assert rec.status_code == 200, rec.text


def test_tripo_35_takes_5m_faces_only_with_detailed_geometry():
    from hf_studio.providers.base import ProviderError

    route = route_of("fal", "tripo/h3.5/image-to-3d")
    base = {"image_url": "https://x/a.png", "face_limit": 3_000_000}
    with pytest.raises(ProviderError) as info:
        route.check(base, {})
    assert info.value.kind == "unsupported"
    route.check({**base, "geometry_quality": "detailed"}, {})
    route.check({**base, "face_limit": 2_000_000}, {})


async def test_one_endpoint_without_price_does_not_sink_the_rest():
    fake = FakeFal()
    fake.unit_price = {"fal-ai/trellis-2": 0.25, "tripo3d/h3.1/image-to-3d": 0.3}
    fake.no_price = {"fal-ai/hunyuan3d-v3/text-to-3d"}
    p = provider(fake)
    try:
        assert await p.fetch_prices() == fake.unit_price
        assert fake.price_calls <= 15  # por mitades, no uno a uno
    finally:
        await p.aclose()


async def test_prices_wait_when_fal_limits_the_requests(monkeypatch):
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr("hf_studio.providers.fal.asyncio.sleep", sleep)
    fake = FakeFal()
    fake.no_price = {"fal-ai/topaz/upscale/video"}  # no se pide: tumbaría el lote
    fake.price_limits = 1
    p = provider(fake)
    try:
        assert await p.fetch_prices() == fake.unit_price
        assert waits == [36]
        used = {
            r.model
            for found in p.routes().values()
            for r in (found if isinstance(found, tuple) else (found,))
        }
        assert fake.price_calls == 1 + -(-len(used - fake.no_price) // 50)  # el 429 y una consulta cada 50
    finally:
        await p.aclose()
