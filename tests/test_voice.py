from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import subprocess
from itertools import pairwise

import httpx
import pytest

from hf_studio.api import create_app
from hf_studio.config import Settings
from hf_studio.db import ApiClient, Job, hash_token
from hf_studio.voice import VOICE_MODEL, effect_graph

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requiere ffmpeg")


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


def streams(path) -> list[str]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    return sorted(out.split())


class FakeElevenLabs:
    def __init__(self, voice_wav: bytes):
        self.voice_wav = voice_wav
        self.calls: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        assert request.headers["xi-api-key"] == "el-key"
        path = request.url.path
        if path == "/v2/voices":
            search = request.url.params.get("search")
            voices = [
                {"voice_id": "v_demon", "name": "Demon", "preview_url": "https://x/p.mp3", "labels": {}}
            ]
            return httpx.Response(
                200, json={"voices": [] if search and search.startswith("hfs-") else voices}
            )
        if path == "/v1/shared-voices":
            return httpx.Response(200, json={"voices": [
                {"voice_id": "lib1", "name": "Ghoul", "public_owner_id": "owner1", "gender": "male"}
            ], "has_more": False})  # fmt: skip
        if path == "/v1/voices/add":
            return httpx.Response(200, json={"voice_id": "clone1", "requires_verification": False})
        if path == "/v1/text-to-voice/design":
            audio = base64.b64encode(self.voice_wav).decode()
            return httpx.Response(200, json={"text": json.loads(request.content)["text"], "previews": [
                {"audio_base_64": audio, "generated_voice_id": f"gen{i}", "media_type": "audio/mpeg",
                 "duration_secs": 3.0, "language": "es"} for i in (1, 2, 3)
            ]})  # fmt: skip
        if path == "/v1/text-to-voice":
            return httpx.Response(200, json={"voice_id": "designed1", "name": "Narrador"})
        if request.method == "DELETE" and path.startswith("/v1/voices/"):
            return httpx.Response(200, json={"status": "ok"})
        if path == "/v1/voices/add/owner1/lib1":
            return httpx.Response(200, json={"voice_id": "added1"})
        if path == "/v1/history":
            return httpx.Response(200, json={"history": [
                {"history_item_id": "h1", "date_unix": 1790310894, "text": "[laughs] Hola como estas", "source": "TTS"},
                {"history_item_id": "h2", "date_unix": 1779388703, "text": "Conoce a Gu", "source": "STS"},
            ], "has_more": False, "last_history_item_id": "h2"})  # fmt: skip
        if path.startswith("/v1/history/") and path.endswith("/audio"):
            return httpx.Response(200, content=self.voice_wav, headers={"content-type": "audio/mpeg"})
        if path == "/v1/user/subscription":
            return httpx.Response(
                200,
                json={
                    "tier": "starter",
                    "character_count": 1000,
                    "character_limit": 30000,
                    "can_use_instant_voice_cloning": True,
                },
            )
        if path.startswith(("/v1/speech-to-speech/", "/v1/text-to-speech/")) or path in (
            "/v1/sound-generation",
            "/v1/music",
            "/v1/audio-isolation",
        ):
            return httpx.Response(200, content=self.voice_wav, headers={"content-type": "audio/wav"})
        return httpx.Response(404, json={"detail": "not found"})


@pytest.fixture
async def voice_env(tmp_path):
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=220:duration=3", str(tmp_path / "voice.wav"))
    fake = FakeElevenLabs((tmp_path / "voice.wav").read_bytes())
    settings = Settings(
        hf_api_key="kid:ksecret",
        elevenlabs_api_key="el-key",
        elevenlabs_base_url="https://api.elevenlabs.test",
        database_url=f"sqlite+aiosqlite:///{tmp_path}/t.db",
        storage_dir=tmp_path / "files",
        worker_enabled=False,
    )
    app = create_app(settings, transport=httpx.MockTransport(fake))
    async with app.router.lifespan_context(app):
        async with app.state.sessions() as s:
            owner = ApiClient(name="ui", key_hash=hash_token("hfs_a"), key_prefix="hfs_a")
            s.add(owner)
            await s.flush()
            source = Job(owner_id=owner.id, model="kling-video/v3.0/std/text-to-video", input={}, input_hash="x",
                         status="completed", outputs=[{"kind": "video", "url": "https://cdn.test/v.mp4"}],
                         files=[{"name": "0-video.mp4", "kind": "video", "index": 0}])  # fmt: skip
            s.add(source)
            await s.commit()
            src_dir = tmp_path / "files" / "outputs" / source.id
            src_dir.mkdir(parents=True)
            ffmpeg("-f", "lavfi", "-i", "testsrc=size=160x120:rate=24:duration=6",
                   "-f", "lavfi", "-i", "sine=frequency=880:duration=6",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                   str(src_dir / "0-video.mp4"))  # fmt: skip
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t",
                                     headers={"Authorization": "Bearer hfs_a"}) as http:  # fmt: skip
            yield app, http, fake, source.id


async def test_estimate_uses_segment_length(voice_env):
    _, http, _, src = voice_env
    body = {"source_generation_id": src, "start": 1, "end": 4, "voice_id": "v_demon"}
    est = (await http.post("/v1/voice/estimate", json=body)).json()
    assert est["seconds"] == 3 and est["usd"] == round(3 / 60 * 0.12, 4)
    # El fin se recorta a la duración real del video.
    long = (await http.post("/v1/voice/estimate", json={**body, "end": 60})).json()
    assert long["end"] == pytest.approx(6, abs=0.1)


async def test_voice_change_end_to_end_with_library_voice(voice_env):
    app, http, fake, src = voice_env
    body = {"source_generation_id": src, "start": 1, "end": 3.5, "voice_id": "lib1",
            "public_owner_id": "owner1", "effect": "monster"}  # fmt: skip
    body["voice_quote"] = (await http.post("/v1/voice/estimate", json=body)).json()["voice_quote"]
    job = await http.post("/v1/voice/changes", json=body, headers={"Idempotency-Key": "k1"})
    assert job.status_code == 202 and job.json()["model"] == VOICE_MODEL
    await asyncio.gather(*app.state.tasks)
    done = (await http.get(f"/v1/generations/{job.json()['id']}")).json()
    assert done["status"] == "completed", done["error"]
    # La voz de la biblioteca se añadió a la cuenta y se convirtió con el id nuevo.
    paths = [c.url.path for c in fake.calls]
    assert "/v1/voices/add/owner1/lib1" in paths and "/v1/speech-to-speech/added1" in paths
    video = await http.get(done["outputs"][0]["file_url"])
    assert video.status_code == 200
    out = app.state.settings.storage_dir / "outputs" / done["id"] / "0-video.mp4"
    assert streams(out) == ["audio", "video"]
    assert done["provider"] == "elevenlabs" and done["cost_usd"] == 0.005 and done["provider_model"]
    # Repetir con la misma clave no lanza otro cambio.
    again = await http.post("/v1/voice/changes", json=body, headers={"Idempotency-Key": "k1"})
    assert again.status_code == 200 and again.json()["id"] == done["id"]


async def test_voice_lists_and_status(voice_env):
    _, http, _, _ = voice_env
    status = (await http.get("/v1/voice/status")).json()
    assert status["credits_left"] == 29000 and status["can_clone"] is True
    mine = (await http.get("/v1/voice/voices")).json()["voices"]
    lib = (await http.get("/v1/voice/voices", params={"library": True, "search": "ghoul"})).json()["voices"]
    assert mine[0]["voice_id"] == "v_demon" and lib[0]["public_owner_id"] == "owner1"


async def test_rejects_bad_segments(voice_env):
    _, http, _, src = voice_env
    body = {"source_generation_id": src, "start": 5.9, "end": 6.0, "voice_id": "v_demon"}
    assert (await http.post("/v1/voice/estimate", json=body)).json()["error"]["code"] == "segment_too_short"
    both = {**body, "source_url": "https://cdn.test/v.mp4"}
    assert (await http.post("/v1/voice/estimate", json=both)).status_code == 422


@pytest.mark.parametrize("effect", ["none", "deep", "monster", "ghost"])
def test_effects_are_valid_ffmpeg_graphs(tmp_path, effect):
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=300:duration=1", str(tmp_path / "in.wav"))
    graph = effect_graph(effect, "0:a", "fx")
    ffmpeg(
        "-i", str(tmp_path / "in.wav"), "-filter_complex", graph, "-map", "[fx]", str(tmp_path / "out.wav")
    )
    assert (tmp_path / "out.wav").stat().st_size > 0


async def test_run_requires_a_server_quote_for_this_request(voice_env):
    app, http, fake, src = voice_env
    body = {"source_generation_id": src, "start": 1, "end": 3, "voice_id": "v_demon"}
    unquoted = await http.post("/v1/voice/changes", json=body)
    assert unquoted.json()["error"]["code"] == "quote_required"
    forged = await http.post("/v1/voice/changes", json={**body, "voice_quote": "vq_inventada"})
    assert forged.json()["error"]["code"] == "quote_invalid"
    quote = (await http.post("/v1/voice/estimate", json=body)).json()["voice_quote"]
    # La cotización es de esta petición: otro tramo no puede usarla.
    other = await http.post("/v1/voice/changes", json={**body, "end": 5, "voice_quote": quote})
    assert other.json()["error"]["code"] == "quote_invalid"
    assert not [c for c in fake.calls if "speech-to-speech" in c.url.path]
    # Y es de un solo uso: con otra clave de idempotencia no se vuelve a cobrar.
    first = await http.post(
        "/v1/voice/changes", json={**body, "voice_quote": quote}, headers={"Idempotency-Key": "a"}
    )
    assert first.status_code == 202
    again = await http.post(
        "/v1/voice/changes", json={**body, "voice_quote": quote}, headers={"Idempotency-Key": "b"}
    )
    assert again.json()["error"]["code"] == "quote_invalid"
    await asyncio.gather(*app.state.tasks)


async def test_changed_duration_is_not_charged(voice_env):
    app, http, fake, src = voice_env
    body = {"source_generation_id": src, "start": 1, "end": 3, "voice_id": "v_demon"}
    quote = (await http.post("/v1/voice/estimate", json=body)).json()["voice_quote"]
    app.state.voice_quotes[quote]["seconds"] = 1.0  # el medio cambió desde que se cotizó
    changed = await http.post("/v1/voice/changes", json={**body, "voice_quote": quote})
    assert changed.status_code == 409 and changed.json()["error"]["code"] == "cost_changed"
    assert not [c for c in fake.calls if "speech-to-speech" in c.url.path]


async def test_same_key_for_another_request_is_a_conflict(voice_env):
    app, http, _, src = voice_env
    body = {"source_generation_id": src, "start": 1, "end": 2, "voice_id": "v_demon"}
    quote = (await http.post("/v1/voice/estimate", json=body)).json()["voice_quote"]
    first = await http.post(
        "/v1/voice/changes", json={**body, "voice_quote": quote}, headers={"Idempotency-Key": "k"}
    )
    assert first.status_code == 202
    ghost = {**body, "effect": "ghost"}
    ghost["voice_quote"] = (await http.post("/v1/voice/estimate", json=ghost)).json()["voice_quote"]
    other = await http.post("/v1/voice/changes", json=ghost, headers={"Idempotency-Key": "k"})
    assert other.status_code == 409 and other.json()["error"]["code"] == "idempotency_conflict"
    await asyncio.gather(*app.state.tasks)


async def test_arbitrary_urls_are_not_opened(voice_env):
    _, http, _, _ = voice_env
    body = {"source_url": "https://169.254.169.254/latest/meta-data", "voice_id": "v_demon"}
    r = await http.post("/v1/voice/estimate", json=body)
    assert r.status_code == 422 and r.json()["error"]["code"] == "untrusted_source"


def test_shorter_converted_voice_only_ducks_while_it_sounds(tmp_path):
    ffmpeg("-f", "lavfi", "-i", "testsrc=size=160x120:rate=24:duration=6", "-f", "lavfi",
           "-i", "sine=frequency=880:duration=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
           "-shortest", str(tmp_path / "src.mp4"))  # fmt: skip
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=220:duration=1", str(tmp_path / "voice.wav"))
    from hf_studio.voice import VoiceChangeIn, mix_command

    body = VoiceChangeIn(source_url="https://x/v.mp4", voice_id="v", start=2, end=5)
    subprocess.run(mix_command(str(tmp_path / "src.mp4"), tmp_path / "voice.wav", tmp_path / "out.mp4",
                               2, 5, body, voiced=1.0), check=True)  # fmt: skip

    def hz(start: float) -> float:
        """Frecuencia dominante por cruces por cero: 220 Hz es la voz nueva, 880 Hz el original."""
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp_path / "out.mp4"), "-ss", str(start), "-t", "0.5",
                              "-f", "s16le", "-ac", "1", "-ar", "8000", "-"], capture_output=True, check=True).stdout  # fmt: skip
        x = memoryview(pcm).cast("h")
        return sum((a < 0) != (b < 0) for a, b in pairwise(x)) / 2 / 0.5

    # Voz nueva de 1 s (2 → 3 s) con el original apagado; después vuelve el original, no un hueco mudo.
    assert abs(hz(2.3) - 220) < 30
    assert abs(hz(3.5) - 880) < 60


def test_mix_never_cuts_the_image_when_source_audio_is_shorter(tmp_path):
    ffmpeg("-f", "lavfi", "-i", "testsrc=size=160x120:rate=24:duration=4", "-f", "lavfi",
           "-i", "sine=frequency=880:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
           str(tmp_path / "src.mp4"))  # fmt: skip
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=220:duration=1", str(tmp_path / "voice.wav"))
    from hf_studio.voice import VoiceChangeIn, mix_command

    body = VoiceChangeIn(source_url="https://x/v.mp4", voice_id="v", start=0.5, end=1.5)
    subprocess.run(mix_command(str(tmp_path / "src.mp4"), tmp_path / "voice.wav", tmp_path / "out.mp4",
                               0.5, 1.5, body, voiced=1.0, total=4.0), check=True)  # fmt: skip
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration",
                          "-of", "csv=p=0", str(tmp_path / "out.mp4")], capture_output=True, text=True, check=True)  # fmt: skip
    assert abs(float(out.stdout) - 4) < 0.1


@pytest.mark.skipif(os.name == "nt", reason="usa sleep y pgrep")
async def test_cancelling_kills_ffmpeg():
    from hf_studio import voice

    task = asyncio.create_task(voice._run("sleep", "30"))
    await asyncio.sleep(0.3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    pgrep = await asyncio.create_subprocess_exec(
        "pgrep", "-f", "^sleep 30$", stdout=asyncio.subprocess.DEVNULL
    )
    assert await pgrep.wait() == 1  # ningún proceso vivo


async def test_one_quote_cannot_pay_two_simultaneous_runs(voice_env):
    app, http, fake, src = voice_env
    body = {"source_generation_id": src, "start": 1, "end": 3, "voice_id": "v_demon"}
    quote = (await http.post("/v1/voice/estimate", json=body)).json()["voice_quote"]
    runs = await asyncio.gather(*[
        http.post("/v1/voice/changes", json={**body, "voice_quote": quote}, headers={"Idempotency-Key": key})
        for key in ("a", "b")
    ])  # fmt: skip
    assert sorted(r.status_code for r in runs) == [202, 409]
    await asyncio.gather(*app.state.tasks)
    assert len([c for c in fake.calls if "speech-to-speech" in c.url.path]) == 1


AUDIO_CASES = [
    ("text-to-speech", {"text": "Hola, soy tu peor pesadilla", "voice_id": "v_demon", "model_id": "eleven_v3"},
     round(27 / 1000 * 0.10, 4), "/v1/text-to-speech/v_demon"),
    ("sound-effects", {"text": "evil laugh echoing in a cave", "duration_seconds": 3}, round(3 / 60 * 0.12, 4),
     "/v1/sound-generation"),
    ("music", {"prompt": "dark horror ambient, low drones", "seconds": 20, "force_instrumental": True},
     round(20 / 60 * 0.15, 4), "/v1/music"),
]  # fmt: skip


@pytest.mark.parametrize(("service", "body", "usd", "upstream"), AUDIO_CASES)
async def test_audio_service_quote_then_run(voice_env, service, body, usd, upstream):
    app, http, fake, _ = voice_env
    assert (await http.post(f"/v1/audio/{service}", json=body)).json()["error"]["code"] == "quote_required"
    est = (await http.post(f"/v1/audio/{service}/estimate", json=body)).json()
    assert est["usd"] == usd and est["audio_quote"].startswith("aq_")
    assert not [c for c in fake.calls if c.url.path == upstream]  # cotizar no llama a ElevenLabs
    job = await http.post(f"/v1/audio/{service}", json={**body, "audio_quote": est["audio_quote"]})
    assert job.status_code == 202
    await asyncio.gather(*app.state.tasks)
    done = (await http.get(f"/v1/generations/{job.json()['id']}")).json()
    assert done["status"] == "completed", done["error"]
    assert done["outputs"][0]["kind"] == "audio"
    assert (await http.get(done["outputs"][0]["file_url"])).status_code == 200
    # El historial dice quién lo generó, con qué modelo y cuánto costó.
    assert done["provider"] == "elevenlabs" and done["cost_usd"] == usd and done["cost_kind"] == "approx"
    sent = next(json.loads(c.content) for c in fake.calls if c.url.path == upstream)
    assert done["provider_model"] == sent["model_id"]  # el modelo que de verdad se envió
    # Cotización de un solo uso.
    again = await http.post(f"/v1/audio/{service}", json={**body, "audio_quote": est["audio_quote"]})
    assert again.json()["error"]["code"] == "quote_invalid"


async def test_isolate_voice_from_a_library_video(voice_env):
    app, http, fake, src = voice_env
    body = {"source_generation_id": src}
    est = (await http.post("/v1/audio/voice-isolator/estimate", json=body)).json()
    assert est["units"] == pytest.approx(6, abs=0.1)
    job = await http.post("/v1/audio/voice-isolator", json={**body, "audio_quote": est["audio_quote"]})
    await asyncio.gather(*app.state.tasks)
    done = (await http.get(f"/v1/generations/{job.json()['id']}")).json()
    assert done["status"] == "completed", done["error"]
    assert [c.url.path for c in fake.calls].count("/v1/audio-isolation") == 1
    assert done["provider"] == "elevenlabs" and done["provider_model"] is None  # aislar no envía modelo


async def test_tts_rejects_text_over_the_model_limit(voice_env):
    _, http, _, _ = voice_env
    r = await http.post(
        "/v1/audio/text-to-speech/estimate",
        json={"text": "a" * 5001, "voice_id": "v", "model_id": "eleven_v3"},
    )
    assert r.status_code == 422


async def run_audio(app, http, service, body):
    est = (await http.post(f"/v1/audio/{service}/estimate", json=body)).json()
    job = (await http.post(f"/v1/audio/{service}", json={**body, "audio_quote": est["audio_quote"]})).json()
    await asyncio.gather(*app.state.tasks)
    return job["id"]


async def test_generated_sounds_land_classified_in_the_library(voice_env):
    app, http, _, _ = voice_env
    await run_audio(
        app, http, "sound-effects", {"text": "evil laugh echoing in a haunted cave", "duration_seconds": 2}
    )
    # El agente puede dar su propia clasificación.
    await run_audio(app, http, "sound-effects", {"text": "zzz", "duration_seconds": 1, "title": "Ronquido de ogro",
                                                 "category": "creature", "tags": ["Ogro"]})  # fmt: skip
    lib = (await http.get("/v1/sounds")).json()
    assert lib["counts"]["laugh"] == 1 and lib["counts"]["creature"] == 1
    laugh = next(s for s in lib["sounds"] if s["category"] == "laugh")
    assert laugh["title"] == "evil laugh echoing in a haunted cave" and "terror" in laugh["tags"]
    ogre = next(s for s in lib["sounds"] if s["category"] == "creature")
    assert ogre["title"] == "Ronquido de ogro" and ogre["tags"] == ["ogro"]
    assert (await http.get(laugh["file_url"])).status_code == 200
    only = (await http.get("/v1/sounds", params={"q": "ogro"})).json()["sounds"]
    assert [s["id"] for s in only] == [ogre["id"]]
    fixed = await http.patch(
        f"/v1/sounds/{laugh['id']}", json={"title": "Risa malvada", "tags": ["Risa", "cueva"]}
    )
    assert fixed.json()["title"] == "Risa malvada" and fixed.json()["tags"] == ["risa", "cueva"]
    bad = await http.patch(f"/v1/sounds/{laugh['id']}", json={"category": "nope"})
    assert bad.status_code == 422


async def test_import_elevenlabs_history_once(voice_env):
    _, http, _, _ = voice_env
    first = (await http.post("/v1/sounds/import-elevenlabs")).json()
    assert first == {"imported": 2, "skipped": 0}
    assert (await http.post("/v1/sounds/import-elevenlabs")).json() == {"imported": 0, "skipped": 2}
    sounds = (await http.get("/v1/sounds")).json()["sounds"]
    assert {s["kind"] for s in sounds} == {"speech", "voice_change"}
    hola = next(s for s in sounds if s["text"].endswith("Hola como estas"))
    assert hola["origin"] == "elevenlabs" and hola["title"] == "Hola como estas" and "laugh" in hola["tags"]


def test_classify_by_what_the_sound_is():
    from hf_studio.sounds import classify

    assert classify("door creaking slowly", "sound_effect")[0] == "foley"
    assert classify("lluvia y truenos de noche", "sound_effect")[0] == "ambience"
    assert classify("gruñido de un monstruo", "sound_effect")[0] == "creature"
    assert classify("[screams] ayuda", "speech") == ("voice", ["scream"])
    assert classify("dark horror ambient", "music") == ("music", ["terror"])
    assert classify("small spider legs scuttling fast", "sound_effect")[0] == "creature"
    assert classify("light switch click followed by a hum", "sound_effect")[0] == "foley"
    assert classify("bip", "sound_effect")[0] == "other"


async def test_listing_sounds_registers_finished_audio_jobs_missing_from_the_library(voice_env):
    """Por esto `list_sounds` no se anuncia como solo lectura en el MCP: listar puede escribir."""
    from sqlalchemy import delete, func, select

    from hf_studio.db import Sound

    app, http, _, _ = voice_env
    await run_audio(app, http, "sound-effects", {"text": "door creaking slowly", "duration_seconds": 1})
    async with app.state.sessions() as s:
        await s.execute(delete(Sound))
        await s.commit()
    assert (await http.get("/v1/sounds")).json()["sounds"][0]["title"] == "door creaking slowly"
    async with app.state.sessions() as s:
        assert await s.scalar(select(func.count()).select_from(Sound)) == 1


async def test_clone_voice_needs_consent_and_enough_voice(voice_env, tmp_path):
    _, http, fake, src = voice_env
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=300:duration=12", str(tmp_path / "mia.wav"))
    sample = {"files": ("mia.wav", (tmp_path / "mia.wav").read_bytes(), "audio/wav")}
    no = await http.post("/v1/voice/clone", data={"name": "Mi voz"}, files=sample)
    assert no.status_code == 422 and no.json()["error"]["code"] == "consent_required"
    assert not [c for c in fake.calls if c.url.path == "/v1/voices/add"]

    # Una muestra de video de 6 s no alcanza los 10 s; con el audio de 12 s sí.
    short = await http.post(
        "/v1/voice/clone", data={"name": "Mi voz", "consent": "true", "source_generation_ids": [src]}
    )
    assert short.json()["error"]["code"] == "samples_too_short"
    ok = await http.post(
        "/v1/voice/clone",
        data={"name": "Mi voz", "consent": "true", "source_generation_ids": [src]},
        files=sample,
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["voice_id"] == "clone1" and ok.json()["sample_seconds"] == pytest.approx(18, abs=0.3)
    sent = [c for c in fake.calls if c.url.path == "/v1/voices/add"][-1].content
    assert sent.count(b'name="files"') == 2 and b'{"language": "es"}' in sent and b"Mi voz" in sent


async def test_clone_voice_rejects_files_that_are_not_media(voice_env):
    _, http, _, _ = voice_env
    r = await http.post(
        "/v1/voice/clone",
        data={"name": "X", "consent": "true"},
        files={"files": ("a.wav", b"#EXTM3U\nhttps://evil/x.ts\n" * 4, "audio/wav")},
    )
    assert r.json()["error"]["code"] == "unsupported_media"


async def test_design_voice_quote_samples_and_save(voice_env):
    _, http, fake, _ = voice_env
    body = {"description": "Hombre de 50 años, acento colombiano paisa, voz grave y cálida"}
    no_quote = await http.post("/v1/voice/design", json=body)
    assert no_quote.json()["error"]["code"] == "quote_invalid"

    est = (await http.post("/v1/voice/design/estimate", json=body)).json()
    assert est["text"].startswith("Hola") and est["usd"] == round(len(est["text"]) / 1000 * 0.10, 6)
    done = (await http.post("/v1/voice/design", json={**body, "voice_quote": est["voice_quote"]})).json()
    assert [p["generated_voice_id"] for p in done["previews"]] == ["gen1", "gen2", "gen3"]
    assert "audio_base_64" not in done["previews"][0]
    sent = json.loads(next(c for c in fake.calls if c.url.path == "/v1/text-to-voice/design").content)
    assert sent["voice_description"] == body["description"] and sent["model_id"] == "eleven_ttv_v4"
    preview = await http.get(done["previews"][1]["preview_url"])
    assert preview.status_code == 200 and preview.content == fake.voice_wav

    # La cotización es de un solo uso y solo se guardan muestras propias.
    again = await http.post("/v1/voice/design", json={**body, "voice_quote": est["voice_quote"]})
    assert again.json()["error"]["code"] == "quote_invalid"
    save = {"generated_voice_id": "gen2", "name": "Narrador", "description": body["description"]}
    saved = await http.post("/v1/voice/design/save", json=save)
    assert saved.status_code == 201 and saved.json()["voice_id"] == "designed1"
    other = await http.post("/v1/voice/design/save", json={**save, "generated_voice_id": "ajena"})
    assert other.status_code == 404


async def test_design_voice_v4_limits_the_guidance_scale(voice_env):
    _, http, _, _ = voice_env
    body = {"description": "A deep calm narrator voice", "language": "en", "guidance_scale": 20}
    assert (await http.post("/v1/voice/design/estimate", json=body)).status_code == 422
    older = {**body, "model_id": "eleven_ttv_v3"}
    assert (await http.post("/v1/voice/design/estimate", json=older)).status_code == 200


def test_current_elevenlabs_models():
    from hf_studio.elevenlabs_audio import MusicIn, SoundEffectIn, TextToSpeechIn, remote_model

    assert remote_model(SoundEffectIn(text="rain")) == "eleven_text_to_sound_v3"
    assert remote_model(MusicIn(prompt="drones")) == "music_v2_5"
    old = TextToSpeechIn(text="hola", voice_id="v", model_id="eleven_turbo_v2_5")
    assert remote_model(old) == "eleven_flash_v2_5"  # retirado: se envía su equivalente


async def test_design_voice_in_another_language_needs_text(voice_env):
    _, http, _, _ = voice_env
    r = await http.post(
        "/v1/voice/design/estimate", json={"description": "A deep calm narrator voice", "language": "fr"}
    )
    assert r.status_code == 422


async def test_delete_voice(voice_env):
    _, http, fake, _ = voice_env
    assert (await http.delete("/v1/voice/voices/clone1")).json() == {"deleted": "clone1"}
    assert fake.calls[-1].method == "DELETE" and fake.calls[-1].url.path == "/v1/voices/clone1"
    assert (await http.delete("/v1/voice/voices/a.b")).status_code == 422
