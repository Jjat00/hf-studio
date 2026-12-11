"""Editing Room: proyecto con cortes de escena, ediciones por tramo (generaciones sobre el recorte) y exportar."""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess

import httpx
import numpy as np
import pytest

from hf_studio.db import Job

from .test_routing import Fakes, env, tick  # noqa: F401  (fixture compartida)

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")

SEEDANCE = "bytedance/seedance-2.5-flash/video-edit"


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


def two_shots(path, seconds=3.0, size="320x240", rate=30):
    """Dos tomas muy distintas (barras de color y patrón de prueba) con un tono bajo de fondo (-30 dB)."""
    ffmpeg(
        "-f", "lavfi", "-i", f"smptebars=size={size}:rate={rate}:duration={seconds}",
        "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}:duration={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency=330:duration={2 * seconds},volume=0.03",
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
    )  # fmt: skip
    return path.read_bytes()


def solid(path, color="red", seconds=1.8, size="480x272", rate=24):
    """Lo que «devuelve el modelo»: otro tamaño, otro fps y algo más corto que el tramo."""
    ffmpeg("-f", "lavfi", "-i", f"color=c={color}:size={size}:rate={rate}:duration={seconds}",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path))  # fmt: skip
    return path.read_bytes()


def frame_rgb(path, t: float) -> np.ndarray:
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json",
         str(path)], capture_output=True, check=True, text=True).stdout)["streams"][0]  # fmt: skip
    return np.frombuffer(out, np.uint8).reshape(probe["height"], probe["width"], 3).astype(int)


def is_red(px) -> bool:
    r, g, b = (int(v) for v in px)
    return r > 180 and g < 70 and b < 70


def stream_info(path) -> dict:
    data = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, check=True, text=True).stdout)  # fmt: skip
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    return {"width": video["width"], "height": video["height"], "frames": int(video["nb_read_frames"]),
            "duration": float(data["format"]["duration"]),
            "audio": any(s["codec_type"] == "audio" for s in data["streams"])}  # fmt: skip


def loudness(path) -> float:
    err = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-map", "0:a:0", "-af", "loudnorm=print_format=json", "-f",
         "null", "-"], capture_output=True, text=True, check=False).stderr  # fmt: skip
    return float(json.JSONDecoder().raw_decode(err, err.rindex("{"))[0]["input_i"])


async def upload(http, data, name="v.mp4"):
    res = await http.post("/v1/uploads", files={"file": (name, data, "video/mp4")})
    assert res.status_code == 201, res.text
    return res.json()["url"]


async def make_project(http, tmp_path, **kw):
    url = await upload(http, two_shots(tmp_path / "src.mp4", **kw))
    res = await http.post("/v1/editing-room/projects", json={"video_url": url, "title": "Demo"})
    assert res.status_code == 201, res.text
    return res.json()


@pytest.fixture
def model_returns(monkeypatch):
    """La salida de APIMart (`cdn.test/am.mp4`) pasa a ser un video real."""
    state = {"data": b"MP4"}
    original = Fakes.__call__

    def call(self, request):
        if request.url.host == "cdn.test" and request.url.path == "/am.mp4":
            return httpx.Response(200, content=state["data"], headers={"content-type": "video/mp4"})
        return original(self, request)

    monkeypatch.setattr(Fakes, "__call__", call)
    return state


async def finish(app, job_id, polls=150):
    for _ in range(polls):
        await tick(app)
        async with app.state.sessions() as s:
            job = await s.get(Job, job_id)
            if job.status in ("completed", "failed", "canceled"):
                return job
        await asyncio.sleep(0.05)
    raise AssertionError("the generation did not finish")


async def edit(http, project_id, start_ms, end_ms, **extra):
    body = {"start_ms": start_ms, "end_ms": end_ms, "model": SEEDANCE,
            "input": {"prompt": "Relight @video1 with warm light", "resolution": "480p"}, **extra}  # fmt: skip
    est = (await http.post(f"/v1/editing-room/projects/{project_id}/edits/estimate", json=body)).json()
    assert est["provider"] == "apimart", est
    res = await http.post(f"/v1/editing-room/projects/{project_id}/edits",
                          json={**body, "max_usd": est["usd"], "max_reserve_usd": est.get("reserve_usd")})  # fmt: skip
    return est, res


async def test_project_is_cut_into_scenes(env, tmp_path):  # noqa: F811
    _, http, _ = env
    project = await make_project(http, tmp_path)
    assert project["media"]["width"] == 320 and project["media"]["has_audio"]
    assert abs(project["duration"] - 6.0) < 0.1
    assert len(project["cuts_ms"]) == 1 and abs(project["cuts_ms"][0] - 3000) <= 40
    assert [round(s["end"]) for s in project["scenes"]] == [3, 6]
    # Los cortes se pueden reemplazar a mano.
    pid = project["id"]
    res = await http.put(f"/v1/editing-room/projects/{pid}/cuts", json={"cuts_ms": [4500, 1500]})
    assert res.json()["cuts_ms"] == [1500, 4500]
    res = await http.put(f"/v1/editing-room/projects/{pid}/cuts", json={"cuts_ms": [9000]})
    assert res.status_code == 422
    listed = (await http.get("/v1/editing-room/projects")).json()["projects"]
    assert [p["id"] for p in listed] == [pid]


async def test_only_own_videos_and_video_edit_models(env, tmp_path):  # noqa: F811
    _, http, _ = env
    res = await http.post("/v1/editing-room/projects", json={"video_url": "https://evil.test/v.mp4"})
    assert res.status_code == 422 and res.json()["error"]["code"] == "untrusted_source"
    project = await make_project(http, tmp_path)
    body = {"start_ms": 0, "end_ms": 2500, "model": "bytedance/seedance-2.0/text-to-video", "input": {}}
    res = await http.post(f"/v1/editing-room/projects/{project['id']}/edits/estimate", json=body)
    assert res.status_code == 422 and res.json()["error"]["code"] == "not_a_video_edit"
    body["model"] = SEEDANCE
    body["end_ms"] = 1000  # menos de 2 s
    res = await http.post(f"/v1/editing-room/projects/{project['id']}/edits/estimate", json=body)
    assert res.status_code == 422 and "at least 2" in res.json()["error"]["message"]


async def test_edit_runs_the_model_on_the_cut_range(env, tmp_path):  # noqa: F811
    app, http, fakes = env
    project = await make_project(http, tmp_path)
    pid = project["id"]
    est, res = await edit(http, pid, 1000, 5000)
    assert res.status_code == 202, res.text
    data = res.json()
    await tick(app)  # el worker lo envía a APIMart
    sent = fakes.sent["apimart"][-1]
    # El modelo recibe el recorte subido, no el video entero: 4 s.
    segment = est["input"]["video_url"]
    assert segment.startswith("https://cdn.test/up-") and segment != project["source_url"]
    cut = tmp_path / "cut.mp4"
    cut.write_bytes(fakes.uploads[int(segment.split("up-")[1].split(".")[0])])
    assert abs(stream_info(cut)["duration"] - 4.0) < 0.1
    assert segment in json.dumps(sent)
    first = data["generation"]["id"]
    room = data["project"]
    assert room["edits"][0]["selected"] == first
    assert room["edits"][0]["versions"][0]["status"] in ("pending", "queued")
    # Un tramo que pisa otra edición se rechaza; otra versión de la misma edición, no.
    _, clash = await edit(http, pid, 2000, 6000)
    assert clash.status_code == 409
    _, again = await edit(http, pid, 1000, 5000, edit_id=data["edit_id"])
    assert again.status_code == 202, again.text
    room = again.json()["project"]
    versions = room["edits"][0]["versions"]
    assert len(versions) == 2 and room["edits"][0]["selected"] == versions[1]["generation_id"]
    # Elegir otra versión, ocultar y quitar.
    patched = (await http.patch(f"/v1/editing-room/projects/{pid}/edits/{data['edit_id']}",
                                json={"selected": first, "hidden": True})).json()  # fmt: skip
    assert patched["edits"][0]["selected"] == first and patched["edits"][0]["hidden"] is True
    bad = await http.patch(f"/v1/editing-room/projects/{pid}/edits/{data['edit_id']}", json={"selected": "x"})
    assert bad.status_code == 422
    gone = (await http.delete(f"/v1/editing-room/projects/{pid}/edits/{data['edit_id']}")).json()
    assert gone["edits"] == []


async def test_export_puts_the_edit_back_in_its_range(env, tmp_path, model_returns):  # noqa: F811
    app, http, fakes = env
    project = await make_project(http, tmp_path)
    pid = project["id"]
    model_returns["data"] = solid(tmp_path / "red.mp4")
    _, res = await edit(http, pid, 1500, 5500)
    job_id = res.json()["generation"]["id"]
    await tick(app)  # envío
    fakes.apimart_task = "completed"
    assert (await finish(app, job_id)).status == "completed"
    exported = (await http.post(f"/v1/editing-room/projects/{pid}/export", json={"view": "final"})).json()
    assert exported["generation"]["cost_usd"] == 0 and exported["skipped"] == []
    job = await finish(app, exported["generation"]["id"])
    assert job.status == "completed", job.error
    out = tmp_path / "files" / "outputs" / job.id / job.files[0]["name"]
    info = stream_info(out)
    # Mismo cuadro, misma duración y mismos cuadros que el origen, aunque la versión era más corta y de 24 fps.
    assert (info["width"], info["height"]) == (320, 240) and info["audio"]
    assert info["frames"] == 180 and abs(info["duration"] - 6.0) < 0.1
    assert is_red(frame_rgb(out, 1.6)[120, 160]) and is_red(frame_rgb(out, 5.4)[120, 160])
    assert not is_red(frame_rgb(out, 1.3)[120, 160]) and not is_red(frame_rgb(out, 5.7)[120, 160])
    # El audio original, subido a -14 LUFS (venía a unos -33).
    assert abs(loudness(out) - (-14)) < 1.5
    room = (await http.get(f"/v1/editing-room/projects/{pid}")).json()
    assert room["exports"][0]["status"] == "completed" and room["exports"][0]["file_url"]


async def test_brush_mask_keeps_only_that_area(env, tmp_path, model_returns):  # noqa: F811
    app, http, fakes = env
    project = await make_project(http, tmp_path)
    pid = project["id"]
    model_returns["data"] = solid(tmp_path / "red.mp4")
    mask = {"x": 0.25, "y": 0.25, "w": 0.5, "h": 0.5, "feather": 0.0}
    _, res = await edit(http, pid, 2000, 6000, mask=mask, tool="brush")
    job_id = res.json()["generation"]["id"]
    await tick(app)
    fakes.apimart_task = "completed"
    await finish(app, job_id)
    exported = (await http.post(f"/v1/editing-room/projects/{pid}/export",
                                json={"view": "split", "normalize_audio": False})).json()  # fmt: skip
    job = await finish(app, exported["generation"]["id"])
    assert job.status == "completed", job.error
    out = tmp_path / "files" / "outputs" / job.id / job.files[0]["name"]
    info = stream_info(out)
    assert (info["width"], info["height"]) == (320, 480)  # original arriba, resultado abajo
    frame = frame_rgb(out, 4.5)
    assert is_red(frame[240 + 120, 160])  # centro de la mitad editada: la zona pintada
    assert not is_red(frame[240 + 10, 10])  # esquina: sigue el original
    assert not is_red(frame[120, 160])  # el original de arriba no cambia


# --- Revisión 168 -------------------------------------------------------------------------------------------


async def test_an_edit_needs_the_approved_price(env, tmp_path):  # noqa: F811
    _, http, _ = env
    project = await make_project(http, tmp_path)
    body = {"start_ms": 0, "end_ms": 4000, "model": SEEDANCE, "input": {"prompt": "Edit @video1"}}
    res = await http.post(f"/v1/editing-room/projects/{project['id']}/edits", json=body)
    assert res.status_code == 422 and res.json()["error"]["code"] == "approval_required"
    tool = {"tool": "angle", "params": {"preset": "front"}, "start_ms": 0, "end_ms": 4000}
    res = await http.post(f"/v1/editing-room/projects/{project['id']}/tools", json=tool)
    assert res.status_code == 422 and res.json()["error"]["code"] == "approval_required"
    room = (await http.get(f"/v1/editing-room/projects/{project['id']}")).json()
    assert room["edits"] == []


async def test_concurrent_edits_are_all_kept(env, tmp_path):  # noqa: F811
    _, http, _ = env
    url = await upload(http, two_shots(tmp_path / "src.mp4", seconds=6.0))
    pid = (await http.post("/v1/editing-room/projects", json={"video_url": url})).json()["id"]
    bodies = []
    for a, b in ((0, 4000), (8000, 12000)):
        body = {"start_ms": a, "end_ms": b, "model": SEEDANCE, "input": {"prompt": "Edit @video1"}}
        est = (await http.post(f"/v1/editing-room/projects/{pid}/edits/estimate", json=body)).json()
        bodies.append({**body, "max_usd": est["usd"], "max_reserve_usd": est.get("reserve_usd")})
    results = await asyncio.gather(
        *(http.post(f"/v1/editing-room/projects/{pid}/edits", json=b, headers={"Idempotency-Key": f"k{i}"})
          for i, b in enumerate(bodies))
    )  # fmt: skip
    assert [r.status_code for r in results] == [202, 202]
    room = (await http.get(f"/v1/editing-room/projects/{pid}")).json()
    assert len(room["edits"]) == 2


async def test_retrying_an_edit_with_its_key_returns_the_same_edit(env, tmp_path):  # noqa: F811
    _, http, _ = env
    project = await make_project(http, tmp_path)
    pid = project["id"]
    body = {"start_ms": 1000, "end_ms": 5000, "model": SEEDANCE, "input": {"prompt": "Edit @video1"}}
    est = (await http.post(f"/v1/editing-room/projects/{pid}/edits/estimate", json=body)).json()
    body |= {"max_usd": est["usd"], "max_reserve_usd": est.get("reserve_usd")}
    first = await http.post(
        f"/v1/editing-room/projects/{pid}/edits", json=body, headers={"Idempotency-Key": "r1"}
    )
    again = await http.post(
        f"/v1/editing-room/projects/{pid}/edits", json=body, headers={"Idempotency-Key": "r1"}
    )
    assert first.status_code == 202 and again.status_code == 202, again.text
    assert again.json()["edit_id"] == first.json()["edit_id"]
    assert again.json()["generation"]["id"] == first.json()["generation"]["id"]
    assert len(again.json()["project"]["edits"][0]["versions"]) == 1


async def test_concurrent_cuts_of_the_same_range_do_not_clash(tmp_path):
    from hf_studio import editing_room as er

    src = tmp_path / "src.mp4"
    two_shots(src)
    dest = tmp_path / "seg" / "0-4000.mp4"
    await asyncio.gather(*(er.cut_segment(src, 0, 4, dest) for _ in range(4)))
    assert abs(stream_info(dest)["duration"] - 4.0) < 0.1
    assert sorted(p.name for p in dest.parent.iterdir()) == ["0-4000.mp4"]


async def test_export_reads_the_local_copy_when_the_source_url_is_gone(env, tmp_path, monkeypatch):  # noqa: F811
    app, http, _ = env
    project = await make_project(http, tmp_path)
    original = Fakes.__call__

    def gone(self, request):
        if request.url.host == "cdn.test" and request.url.path.startswith("/up-0"):
            return httpx.Response(403)
        return original(self, request)

    monkeypatch.setattr(Fakes, "__call__", gone)
    # Sin la caché sembrada al crear (otro servidor, caché borrada): exportar la vuelve a sembrar.
    shutil.rmtree(tmp_path / "files" / "sources", ignore_errors=True)
    exported = (await http.post(f"/v1/editing-room/projects/{project['id']}/export", json={})).json()
    job = await finish(app, exported["generation"]["id"])
    assert job.status == "completed", job.error


async def test_cuts_land_on_time_with_variable_frame_rate(tmp_path):
    from hf_studio import editing_room as er

    a, b, out = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "vfr.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=c=blue:size=160x120:rate=10:duration=2", "-c:v", "libx264", "-pix_fmt",
           "yuv420p", str(a))  # fmt: skip
    ffmpeg("-f", "lavfi", "-i", "color=c=green:size=160x120:rate=30:duration=2", "-c:v", "libx264", "-pix_fmt",
           "yuv420p", str(b))  # fmt: skip
    ffmpeg("-i", str(a), "-i", str(b), "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]",
           "-fps_mode", "vfr", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out))  # fmt: skip
    media = await er.analyze(out)
    assert len(media["cuts_ms"]) == 1 and abs(media["cuts_ms"][0] - 2000) <= 100, media["cuts_ms"]


async def test_a_project_stops_at_the_export_limit(env, tmp_path, monkeypatch):  # noqa: F811
    from hf_studio import editing_room as er

    _, http, _ = env
    monkeypatch.setattr(er, "MAX_EDITS", 1)
    project = await make_project(http, tmp_path)
    _, first = await edit(http, project["id"], 0, 4000)
    assert first.status_code == 202
    # Una edición más no cabe al exportar: se rechaza antes de crear (y cobrar) la generación.
    body = {"start_ms": 4000, "end_ms": 6000, "model": "kling-video/v4.0-flash/video-edit",
            "input": {"prompt": "Edit @video_1", "duration": 3}, "max_usd": 5, "max_reserve_usd": 5}  # fmt: skip
    res = await http.post(f"/v1/editing-room/projects/{project['id']}/edits", json=body)
    assert res.status_code == 422 and res.json()["error"]["code"] == "too_many_edits", res.text


# --- Revisión 169 -------------------------------------------------------------------------------------------


async def test_deleting_waits_for_an_edit_in_progress(env, tmp_path, monkeypatch):  # noqa: F811
    app, http, _ = env
    project = await make_project(http, tmp_path)
    pid = project["id"]
    body = {"start_ms": 0, "end_ms": 4000, "model": SEEDANCE, "input": {"prompt": "Edit @video1"}}
    est = (await http.post(f"/v1/editing-room/projects/{pid}/edits/estimate", json=body)).json()
    body |= {"max_usd": est["usd"], "max_reserve_usd": est.get("reserve_usd")}
    router = app.state.router
    original = router.plan
    entered, release = asyncio.Event(), asyncio.Event()

    async def slow_plan(*args, **kwargs):
        entered.set()
        await release.wait()
        return await original(*args, **kwargs)

    monkeypatch.setattr(router, "plan", slow_plan)
    editing = asyncio.create_task(http.post(f"/v1/editing-room/projects/{pid}/edits", json=body))
    await entered.wait()
    deleting = asyncio.create_task(http.delete(f"/v1/editing-room/projects/{pid}"))
    await asyncio.sleep(0.2)
    assert not deleting.done()  # espera al candado del proyecto
    release.set()
    done, gone = await editing, await deleting
    assert done.status_code == 202 and gone.status_code == 204
    assert (await http.get(f"/v1/editing-room/projects/{pid}")).status_code == 404


async def test_strip_and_tool_params_are_kept(env, tmp_path):  # noqa: F811
    _, http, _ = env
    project = await make_project(http, tmp_path)
    pid = project["id"]
    strip = project["media"]["strip"]
    assert strip["count"] == 6 and strip["interval"] == 1.0
    res = await http.get(f"/v1/editing-room/projects/{pid}/strip")
    assert res.status_code == 200 and res.content[:2] == b"\xff\xd8"
    body = {"tool": "camera_move", "params": {"preset": "dollyin"}, "start_ms": 1000, "end_ms": 5000}
    est = (await http.post(f"/v1/editing-room/projects/{pid}/tools/estimate", json=body)).json()
    res = await http.post(f"/v1/editing-room/projects/{pid}/tools",
                          json={**body, "max_usd": est["usd"], "max_reserve_usd": est.get("reserve_usd")})  # fmt: skip
    assert res.json()["project"]["edits"][0]["params"] == {"preset": "dollyin", "shot": "auto"}
    # Un prompt sin contenido cuenta como no enviado: 422, nunca un 500.
    for empty in ("   ", "..."):
        bad = await http.post(f"/v1/editing-room/projects/{pid}/tools/estimate",
                              json={"tool": "camera_move", "params": {"prompt": empty}, "start_ms": 0, "end_ms": 4000})  # fmt: skip
        assert bad.status_code == 422, bad.text
