"""Cinema Studio desde fuera (Codex, scripts): elementos por nombre, @nombre resuelto por el servidor y lista de
tomas escrita por API, con las generaciones anotadas en su toma."""

from __future__ import annotations

from hf_studio import mentions

from .test_elements import create
from .test_routing import T2V, VIDEO, env  # noqa: F401  (fixture)

CINEMA = "higgsfield/cinema-studio/4.0"
SCHEMA = {"properties": {"prompt": {"type": "string"}, "image_urls": {"type": "array", "maxItems": 4}}}


def el(name: str, n: int = 2) -> dict:
    return {"id": f"el_{name}", "name": name, "category": "character", "description": f"{name} look",
            "image_urls": [f"https://cdn/{name}/{i}.png" for i in range(n)]}  # fmt: skip


def test_mentions_ignore_reference_words_and_repeat_once():
    assert mentions.mentioned_names("@Jake y @jake con @imagen1, a@b.com y @bodega.") == ["jake", "bodega"]


def test_cinema_cites_the_first_image_after_the_existing_ones():
    out, used, warnings = mentions.apply(
        CINEMA, SCHEMA, {"prompt": "@jake enters @bodega", "image_urls": ["https://mine.png"]},
        {"jake": el("jake"), "bodega": el("bodega")},
    )  # fmt: skip
    assert out["prompt"] == "jake <<<image_2>>> enters bodega <<<image_4>>>"
    assert out["image_urls"] == ["https://mine.png", "https://cdn/jake/0.png", "https://cdn/jake/1.png",
                                 "https://cdn/bodega/0.png"]  # fmt: skip
    assert [u["mention"] for u in used] == ["@jake", "@bodega"]
    assert any("full" in w for w in warnings)  # bodega no cupo entera (máximo 4)


def test_other_models_get_the_description_and_kling_3_gets_the_element_id():
    out, _, _ = mentions.apply("some/model", SCHEMA, {"prompt": "@jake runs"}, {"jake": el("jake")})
    assert out["prompt"] == "jake (jake look) runs" and len(out["image_urls"]) == 2
    kling = {"properties": {"prompt": {"type": "string"}, "elements": {"type": "array"}}}
    out, used, _ = mentions.apply("kling-video/v3.0/pro/text-to-video", kling, {"prompt": "@jake runs"},
                                  {"jake": el("jake")})  # fmt: skip
    assert out == {"prompt": "@jake runs", "elements": ["el_jake"]} and used[0]["field"] == "elements"
    out, _, warnings = mentions.apply("some/model", SCHEMA, {"prompt": "@nobody"}, {})
    assert out["prompt"] == "@nobody" and "@nobody" in warnings[0]


async def test_elements_by_name_and_resolved_by_the_server(env):  # noqa: F811
    _, http, _ = env
    made = (await create(http, name="hero_fox")).json()
    for ref in ("hero_fox", "@Hero_Fox", made["id"]):
        assert (await http.get(f"/v1/elements/{ref}")).json()["id"] == made["id"]
    assert (await http.get("/v1/elements/nobody")).status_code == 404
    r = await http.post(
        "/v1/elements/resolve", json={"model": CINEMA, "input": {"prompt": "@hero_fox jumps"}}
    )
    body = r.json()
    assert r.status_code == 200, r.text
    assert body["input"]["prompt"] == "hero fox <<<image_1>>> jumps"
    assert len(body["input"]["image_urls"]) == 2 and body["elements"][0]["id"] == made["id"]
    assert (await http.post("/v1/elements/resolve", json={"model": "nope", "input": {}})).status_code == 404


async def test_shots_written_by_api_with_element_names_and_linked_generations(env):  # noqa: F811
    _, http, _ = env
    fox = (await create(http, name="hero_fox")).json()
    project = (await http.post("/v1/projects", json={"name": "Corto"})).json()
    url = f"/v1/projects/{project['id']}/shots"
    r = await http.post(url, json={"shots": [
        {"scene": "1", "number": "1A", "purpose": "Intro", "shot_size": "WS", "element_ids": ["@hero_fox"],
         "model_id": T2V, "prompt": "@hero_fox wakes up"},
        {"scene": "1", "number": "1B", "purpose": "Close", "shot_size": "CU"},
    ]})  # fmt: skip
    assert r.status_code == 200, r.text
    shots = r.json()["shots"]
    assert [s["number"] for s in shots] == ["1A", "1B"] and shots[0]["element_ids"] == [fox["id"]]
    # Misma escena y número: se actualiza, no se duplica.
    again = await http.post(url, json={"shots": [{"scene": "1", "number": "1B", "notes": "slower"}]})
    assert again.json()["shots"][0]["id"] == shots[1]["id"]
    assert len((await http.get(url)).json()["shots"]) == 2
    bad = await http.post(url, json={"shots": [{"number": "2", "element_ids": ["@nobody"]}]})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_shot"

    job = await http.post("/v1/generations", json={"model": T2V, "input": VIDEO, "max_usd": 0.71,
                                                   "shot_id": shots[0]["id"]})  # fmt: skip
    assert job.status_code == 202, job.text
    assert job.json()["project_id"] == project["id"]
    shot = (await http.get(url)).json()["shots"][0]
    assert shot["take_job_ids"] == [job.json()["id"]] and shot["status"] == "generating"
    other = (await http.post("/v1/projects", json={"name": "Otro"})).json()
    wrong = await http.post("/v1/generations", json={"model": T2V, "input": VIDEO, "max_usd": 0.71,
                                                     "shot_id": shots[0]["id"], "project_id": other["id"]})  # fmt: skip
    assert wrong.json()["error"]["code"] == "shot_not_in_project"


async def test_outputs_have_a_short_reference_the_user_can_cite(env):  # noqa: F811
    _, http, _ = env
    job = (await http.post("/v1/generations", json={"model": T2V, "input": VIDEO, "max_usd": 0.71})).json()
    short = job["id"].replace("-", "")[:6]
    assert job["ref"] == short
    for ref in (short, f"%23{short}", f"{short.upper()}-1"):  # %23: «#» escrito en la URL
        assert (await http.get(f"/v1/generations/{ref}")).json()["id"] == job["id"]
    assert (await http.get("/v1/outputs/zz-1")).json()["error"]["code"] == "invalid_ref"
    # Sin salidas todavía: la referencia existe, pero no su salida 1.
    assert (await http.get(f"/v1/outputs/{short}-1")).json()["error"]["code"] == "output_not_found"
    assert (await http.get("/v1/generations/ffffff")).status_code == 404


async def test_a_finished_output_is_found_by_its_reference(env):  # noqa: F811
    from .test_director import finished_job

    app, http, _ = env
    job_id = await finished_job(app, "image", b"\x89PNG\r\n\x1a\n")
    ref = job_id.replace("-", "")[:6] + "-1"
    assert (await http.get(f"/v1/generations/{job_id}")).json()["outputs"][0]["ref"] == ref
    found = (await http.get(f"/v1/outputs/{ref}")).json()
    assert found["generation_id"] == job_id and found["output_index"] == 0 and found["prompt"] == "fox"
