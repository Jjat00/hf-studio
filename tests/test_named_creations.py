"""Creaciones con nombre: una generación se guarda como elemento y se cita con @nombre en el chat."""

from __future__ import annotations

from hf_studio import supercomputer as sc

from .test_director import finished_job
from .test_supercomputer import env, send  # noqa: F401  (fixture)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


async def test_a_generation_gets_a_name_and_the_chat_knows_who_it_is(env):  # noqa: F811
    app, http, claude = env
    job_id = await finished_job(app, "image", PNG)
    named = await http.post(
        "/v1/elements/from-generations",
        json={"name": "Jake", "category": "character", "sources": [{"generation_id": job_id}]},
    )
    assert named.status_code == 201, named.text
    element = named.json()
    # El nombre se guarda en minúsculas y, sin descripción, vale el prompt de la generación.
    assert (
        element["name"] == "jake" and element["description"] == "fox" and element["category"] == "character"
    )

    claude.script = [([{"type": "text", "text": "Listo."}], "end_turn")]
    chat = (await http.post("/v1/chats", json={})).json()
    await send(http, chat["id"], "Pon a @Jake corriendo por @bosque, como en @imagen1")
    content = claude.requests[0]["messages"][-1]["content"]
    block = next(b["text"] for b in content if b["type"] == "text" and "<studio_elements>" in b["text"])
    assert f"@jake = element {element['id']} (character): fox" in block
    assert "@bosque" not in block  # no existe: el agente lo dice, no lo inventa
    assert any(b["type"] == "image" for b in content)  # Claude ve a Jake


async def test_naming_checks_the_name_and_the_output(env):  # noqa: F811
    app, http, _ = env
    job_id = await finished_job(app, "image", PNG)
    bad = await http.post(
        "/v1/elements/from-generations", json={"name": "9x", "sources": [{"generation_id": job_id}]}
    )
    assert bad.status_code == 422
    missing = await http.post(
        "/v1/elements/from-generations",
        json={"name": "jake", "sources": [{"generation_id": job_id, "output_index": 3}]},
    )
    assert missing.status_code == 404
    ok = {"name": "jake", "sources": [{"generation_id": job_id}]}
    assert (await http.post("/v1/elements/from-generations", json=ok)).status_code == 201
    assert (await http.post("/v1/elements/from-generations", json=ok)).status_code == 409


def test_element_mentions_skip_chat_media_and_repeats():
    text = "@Jake y @jake con @imagen2, @video1 y (@Bosque_Oscuro). correo a@b.com"
    assert sc.element_mentions(text) == ["jake", "bosque_oscuro"]


async def test_a_name_remembers_its_generation_and_old_ones_are_found_by_content(env):  # noqa: F811
    from sqlalchemy import null, update

    from hf_studio.db import Element

    app, http, _ = env
    job_id = await finished_job(app, "image", PNG)
    other = await finished_job(app, "image", PNG + b"\x01")
    named = await http.post("/v1/elements/from-generations",
                            json={"name": "jake", "sources": [{"generation_id": job_id}]})  # fmt: skip
    assert named.json()["sources"] == [{"generation_id": job_id, "output_index": 0}]
    found = (await http.get("/v1/elements", params={"generation_id": job_id})).json()["elements"]
    assert [e["name"] for e in found] == ["jake"]
    assert (await http.get("/v1/elements", params={"generation_id": other})).json()["elements"] == []

    # Un elemento de antes (sin `sources`) recupera su generación por el contenido de su imagen.
    async with app.state.sessions() as s:
        await s.execute(update(Element).values(sources=null()))  # como una base anterior: NULL de SQL
        await s.commit()
    await app.state.worker.purge_elements()
    found = (await http.get("/v1/elements", params={"generation_id": job_id})).json()["elements"]
    assert [e["sources"] for e in found] == [[{"generation_id": job_id, "output_index": 0}]]


async def test_the_project_list_brings_its_folders(env):  # noqa: F811
    _, http, _ = env
    made = (await http.post("/v1/projects", json={"name": "Corto"})).json()
    await http.post(f"/v1/projects/{made['id']}/folders", json={"name": "Personajes"})
    listed = (await http.get("/v1/projects")).json()["projects"]
    assert [f["name"] for f in listed[0]["folders"]] == ["Personajes"]
