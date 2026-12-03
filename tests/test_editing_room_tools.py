"""Herramientas del Editing Room: modelo y prompt de cada una, y sus rutas."""

from __future__ import annotations

import shutil

import pytest

from hf_studio import editing_room_tools as ert

from .test_editing_room import make_project
from .test_routing import Fakes, env, tick  # noqa: F401  (fixture compartida)


def req(tool, **params):
    return ert.ToolRequest(tool=tool, params=ert.ToolParams(**params))


def test_presets_come_from_the_editing_room_catalogue():
    data = ert.public()
    assert len(data["angles"]) == 16 and len(data["camera_moves"]) == 18 and len(data["relight"]) == 16
    tools = {t["id"]: t for t in data["tools"]}
    assert tools["relight"]["default_model"] == ert.KLING_FLASH
    assert tools["angle"]["default_model"] == ert.SEEDANCE_FLASH and tools["angle"]["match_color"]


def test_relight_preset_is_described_physically_never_by_name():
    model, data = ert.build(req("relight", preset="moon"), 3.2, "16:9")
    assert model == ert.KLING_FLASH
    prompt = data["prompt"]
    assert prompt.startswith("Edit @video_1.") and "KEEP:" in prompt
    assert (
        "cool blue" in prompt and "from behind, on the frame-right side" in prompt and "from above" in prompt
    )
    assert "moon" not in prompt.lower()  # «Moonlight» pintó una luna (prueba del 2026-12-01)
    assert data["duration"] == 4 and data["aspect_ratio"] == "16:9" and data["resolution"] == "720p"
    _, two = ert.build(req("relight", preset="neon"), 4, "16:9")
    assert two["prompt"].count(" light (#") == 2 and "magenta" in two["prompt"] and "cyan" in two["prompt"]


def test_angle_camera_location_and_person():
    model, data = ert.build(req("angle", preset="low_q3l"), 4, "16:9")
    assert model == ert.SEEDANCE_FLASH and data == {**data, "resolution": "480p", "generate_audio": False}
    assert "45 degrees around the person toward frame-left" in data["prompt"]
    assert "lowered 20 degrees below the eye line" in data["prompt"]
    _, wide = ert.build(req("angle", azimuth=90, elevation=30, shot="ws"), 4, "16:9")
    assert (
        "90 degrees" in wide["prompt"]
        and "toward frame-right" in wide["prompt"]
        and "a wide shot" in wide["prompt"]
    )
    _, move = ert.build(req("camera_move", preset="dollyin"), 4, "16:9")
    assert "the camera travels forward toward the person" in move["prompt"]
    _, place = ert.build(req("location", prompt="a modern podcast studio with wooden panels"), 4, "16:9")
    assert "now in a modern podcast studio" in place["prompt"] and "image_urls" not in place
    _, person = ert.build(req("swap_person", reference_image_url="https://cdn.test/p.png"), 4, "16:9")
    assert person["image_urls"] == ["https://cdn.test/p.png"] and "person in @image1" in person["prompt"]
    _, described = ert.build(
        req("brush", prompt="Make the hoodie red.", description="A man talks to camera."), 4, ""
    )
    assert "SOURCE: A man talks to camera." in described["prompt"]


def test_limits_and_models():
    with pytest.raises(ert.EditingToolError, match="at least 4"):
        ert.build(req("angle", preset="front"), 3.0, "16:9")
    assert ert.build(req("relight", preset="rim"), 3.0, "16:9")[0] == ert.KLING_FLASH  # Kling desde 3 s
    with pytest.raises(ert.EditingToolError, match="runs on"):
        ert.build(
            ert.ToolRequest(tool="angle", params=ert.ToolParams(preset="front"), model=ert.KLING_FLASH), 4, ""
        )
    with pytest.raises(ert.EditingToolError, match="Unknown"):
        ert.build(req("relight", preset="nope"), 4, "16:9")
    with pytest.raises(ValueError, match="reference image"):
        req("swap_person")
    assert ert.aspect_of(1280, 720) == "16:9" and ert.aspect_of(720, 1280) == "9:16"
    assert ert.aspect_of(1000, 1000) == "1:1" and ert.aspect_of(1440, 1080) == "adaptive"
    _, kling = ert.build(ert.ToolRequest(tool="location", params=ert.ToolParams(prompt="a beach"),
                                         model=ert.KLING_FLASH), 5.0, "9:16")  # fmt: skip
    assert kling["prompt"].startswith("Edit @video_1.") and kling["duration"] == 5


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
async def test_tool_routes(env, tmp_path):  # noqa: F811
    _, http, _ = env
    presets = (await http.get("/v1/editing-room/presets")).json()
    assert {t["id"] for t in presets["tools"]} == set(ert.MODELS)
    project = await make_project(http, tmp_path)
    pid = project["id"]
    body = {"tool": "angle", "params": {"preset": "high_q3r"}, "start_ms": 1000, "end_ms": 5000}
    est = (await http.post(f"/v1/editing-room/projects/{pid}/tools/estimate", json=body)).json()
    assert est["model"] == ert.SEEDANCE_FLASH and est["provider"] == "apimart"
    assert "toward frame-right" in est["input"]["prompt"] and est["input"]["video_url"].startswith(
        "https://cdn.test/"
    )
    res = await http.post(f"/v1/editing-room/projects/{pid}/tools",
                          json={**body, "max_usd": est["usd"], "max_reserve_usd": est.get("reserve_usd")})  # fmt: skip
    assert res.status_code == 202, res.text
    edit = res.json()["project"]["edits"][0]
    assert edit["tool"] == "angle" and edit["match_color"] is True and edit["label"] == "high_q3r"
    # Un tramo corto para Seedance se rechaza antes de cotizar.
    short = {**body, "start_ms": 5000, "end_ms": 6000}
    bad = await http.post(f"/v1/editing-room/projects/{pid}/tools/estimate", json=short)
    assert bad.status_code == 422
    # La persona de referencia solo puede ser propia; el fotograma sí lo es.
    swap = {"tool": "swap_person", "params": {"reference_image_url": "https://evil.test/p.png"}, "start_ms": 0,
            "end_ms": 4000}  # fmt: skip
    rejected = await http.post(f"/v1/editing-room/projects/{pid}/tools/estimate", json=swap)
    assert rejected.status_code == 422 and rejected.json()["error"]["code"] == "untrusted_source"
    frame = (await http.post(f"/v1/editing-room/projects/{pid}/frame", json={"t_ms": 2000})).json()
    assert frame["url"].startswith("https://cdn.test/up-")
    again = (await http.post(f"/v1/editing-room/projects/{pid}/frame", json={"t_ms": 2000})).json()
    assert again["url"] == frame["url"]  # el mismo fotograma se sube una sola vez
    swap["params"]["reference_image_url"] = frame["url"]
    ok = (await http.post(f"/v1/editing-room/projects/{pid}/tools/estimate", json=swap)).json()
    assert ok["input"]["image_urls"] == [frame["url"]]
