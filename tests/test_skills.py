"""Skills de Supercomputer: CRUD, importar un SKILL.md y usarlas en el chat (con /nombre o por el agente)."""

from __future__ import annotations

import json
import re
from itertools import pairwise
from pathlib import Path

import pytest

from hf_studio import skills as skill_files
from hf_studio.skills import SkillError, builtin, invoked, parse_skill_md
from hf_studio.supercomputer import SAMPLE_ID

from .test_supercomputer import env, send, tool  # noqa: F401  (fixture)

SKILL_MD = """---
name: Ads UGC
description: Guion de anuncio UGC en 3 actos para TikTok y Reels.
---
# Cómo hacerlo
1. Gancho en 2 s.
"""


def test_parse_skill_md_and_mentions():
    assert parse_skill_md(SKILL_MD) == (
        "ads-ugc",
        "Guion de anuncio UGC en 3 actos para TikTok y Reels.",
        "# Cómo hacerlo\n1. Gancho en 2 s.",
    )
    with pytest.raises(SkillError):
        parse_skill_md("sin frontmatter")
    assert invoked("hazlo con /ads-ugc y /nada, otra vez /ads-ugc. ruta a/b /x", {"ads-ugc", "x"}) == [
        "ads-ugc",
        "x",
    ]
    assert invoked("http://web.test/ads-ugc", {"ads-ugc"}) == []


async def test_skills_crud_and_import(env):  # noqa: F811
    _, http, _ = env
    made = await http.post("/v1/skills", json={"skill_md": SKILL_MD})
    assert made.status_code == 201 and made.json()["slug"] == "ads-ugc"
    assert (await http.post("/v1/skills", json={"skill_md": SKILL_MD})).json()["error"][
        "code"
    ] == "skill_exists"
    bad = await http.post("/v1/skills", json={"slug": "Mal Nombre", "description": "x", "body": "y"})
    assert bad.json()["error"]["code"] == "invalid_slug"
    listed = (await http.get("/v1/skills")).json()["skills"]
    assert listed[0]["slug"] == "ads-ugc" and listed[0]["files"] == [] and "body" not in listed[0]
    edited = await http.put(
        "/v1/skills/ads-ugc", json={"slug": "ugc", "description": "Otra", "body": "Pasos"}
    )
    assert edited.json()["slug"] == "ugc" and (await http.get("/v1/skills/ugc")).json()["body"] == "Pasos"
    assert (await http.delete("/v1/skills/ugc")).status_code == 204
    assert (await http.get("/v1/skills/ugc")).status_code == 404


async def test_a_slash_skill_goes_with_the_message_and_the_agent_can_load_one(env):  # noqa: F811
    _, http, claude = env
    await http.post("/v1/skills", json={"skill_md": SKILL_MD})
    chat = (await http.post("/v1/chats", json={})).json()
    events = await send(http, chat["id"], "/ads-ugc anuncio para mi michelada")
    content = claude.requests[0]["messages"][0]["content"]
    assert any(
        b["text"].startswith('<skill name="ads-ugc">\n# Cómo hacerlo') for b in content if b["type"] == "text"
    )
    assert content[-1]["text"] == "/ads-ugc anuncio para mi michelada"
    assert (
        events[-1]["chat"]["messages"][0]["text"] == "/ads-ugc anuncio para mi michelada"
    )  # se ve como se escribió

    claude.script = [([tool("list_skills", {}), tool("use_skill", {"name": "/ads-ugc"}, 2)], "tool_use")]
    await send(http, chat["id"], "otro anuncio")
    results = claude.requests[2]["messages"][-1]["content"]
    assert json.loads(results[0]["content"])["skills"][0]["name"] == "ads-ugc"
    assert json.loads(results[1]["content"])["instructions"].startswith("# Cómo hacerlo")


async def test_reference_files_are_read_on_demand(env):  # noqa: F811
    _, http, claude = env
    files = {"references/master.md": "# Máster\nÁngulos…", "references/plantillas/01-chat.md": "Plantilla 1"}
    made = await http.post("/v1/skills", json={"skill_md": SKILL_MD, "files": files})
    assert [f["path"] for f in made.json()["files"]] == sorted(files)
    bad = await http.post(
        "/v1/skills", json={"slug": "x", "description": "d", "body": "b", "files": {"../etc": "x"}}
    )
    assert bad.json()["error"]["code"] == "invalid_file"
    got = await http.get("/v1/skills/ads-ugc/files/references/master.md")
    assert got.json()["content"].startswith("# Máster")
    # Editar sin `files` conserva los archivos
    await http.put("/v1/skills/ads-ugc", json={"slug": "ads-ugc", "description": "d", "body": "b"})
    assert len((await http.get("/v1/skills/ads-ugc")).json()["files"]) == 2

    chat = (await http.post("/v1/chats", json={})).json()
    claude.script = [
        (
            [tool("read_skill_file", {"name": "ads-ugc", "path": "references/plantillas/01-chat.md"})],
            "tool_use",
        )
    ]
    await send(http, chat["id"], "/ads-ugc un anuncio")
    block = next(
        b["text"] for b in claude.requests[0]["messages"][0]["content"] if b["text"].startswith("<skill")
    )
    assert "- references/master.md" in block  # la lista de archivos va con la skill, no su contenido
    result = json.loads(claude.requests[1]["messages"][-1]["content"][0]["content"])
    assert result["content"] == "Plantilla 1"


async def test_builtin_skills_are_installed_once(env):  # noqa: F811
    _, http, _ = env
    listed = [s["slug"] for s in (await http.get("/v1/skills")).json()["skills"]]
    assert "character-sheet" in listed
    sheet = (await http.get("/v1/skills/character-sheet")).json()
    assert (
        "sin la cabeza" in sheet["description"] and "BOTTOM" not in sheet["body"] and "16:9" in sheet["body"]
    )
    await http.delete("/v1/skills/character-sheet")
    listed = [s["slug"] for s in (await http.get("/v1/skills")).json()["skills"]]
    assert "character-sheet" not in listed  # borrada por el usuario: no vuelve


def test_anime_skill_ships_with_its_example():
    description, body, files, card = builtin()["escena-anime"]
    assert "Kling 4.5" in description and card["category"] == "video"
    example = files["references/ejemplo-tormenta.md"]
    assert "references/ejemplo-tormenta.md" in body and "CAMERA LIFE" in example
    # Las tomas del ejemplo van seguidas y suman los 30 s que anuncia.
    spans = [
        (int(a) * 60 + int(b), int(c) * 60 + int(d))
        for a, b, c, d in re.findall(r"^(\d):(\d\d)-(\d):(\d\d) ", example, re.MULTILINE)
    ]
    assert spans[0][0] == 0 and spans[-1][1] == 30
    assert all(prev[1] == nxt[0] for prev, nxt in pairwise(spans))
    assert all(2 <= end - start <= 4 for start, end in spans)


def test_anime_references_are_linked_and_well_timed():
    _, body, files, _ = builtin()["escena-anime"]
    assert all(
        path in body for path in files
    )  # el agente solo lee los archivos que nombran las instrucciones
    example = files["references/otros-tonos.md"]
    spans = [
        (int(a) * 60 + int(b), int(c) * 60 + int(d))
        for a, b, c, d in re.findall(r"^(\d):(\d\d)-(\d):(\d\d) ", example, re.MULTILINE)
    ]
    assert spans[0][0] == 0 and spans[-1][1] == 24 and "24-second" in example
    assert all(prev[1] == nxt[0] for prev, nxt in pairwise(spans))


def test_anime_samples_have_their_picture():
    _, body, files, _ = builtin()["escena-anime"]
    ids = re.findall(r"`(anime/[a-z0-9-]+)`", body + files["references/estilos.md"])
    assert len(ids) == len(set(ids)) == 20
    assert all(SAMPLE_ID.fullmatch(i) for i in ids)
    samples = Path(__file__).parents[1] / "web/public/samples"
    assert [i for i in ids if not (samples / f"{i}.jpg").is_file()] == []


@pytest.mark.parametrize("edited", [False, True])
async def test_builtin_skills_are_updated_unless_the_user_edited_them(env, monkeypatch, edited):  # noqa: F811
    _, http, _ = env
    old = {"slug": "escena-anime", "description": "Versión anterior", "body": "Pasos viejos", "files": {}}
    monkeypatch.setattr(
        skill_files,
        "SUPERSEDED",
        {"escena-anime": {skill_files.digest(old["description"], old["body"], old["files"])}},
    )
    body = "Mis pasos" if edited else old["body"]
    assert (await http.post("/v1/skills", json={**old, "body": body})).status_code < 300
    await http.get("/v1/skills")
    now = (await http.get("/v1/skills/escena-anime")).json()
    assert now["body"] == (body if edited else builtin()["escena-anime"][1])
    assert bool(now["files"]) is not edited


def test_current_builtin_skills_are_not_marked_as_superseded():
    for slug, (description, body, files, _) in builtin().items():
        assert not skill_files.outdated(slug, description, body, files)


async def test_skill_card_for_the_gallery(env):  # noqa: F811
    _, http, claude = env
    md = SKILL_MD.replace(
        "description:",
        "summary: Guiones UGC listos para grabar.\ncategory: anuncios\nexamples:\n  - Anuncio de 20 s para mi café\ndescription:",
    )
    made = (await http.post("/v1/skills", json={"skill_md": md})).json()
    assert made["card"] == {
        "summary": "Guiones UGC listos para grabar.",
        "category": "anuncios",
        "examples": ["Anuncio de 20 s para mi café"],
    }
    # Editar sin `card` la conserva; con `card`, la reemplaza (y se validan categoría y tamaños).
    await http.put("/v1/skills/ads-ugc", json={"slug": "ads-ugc", "description": "Otra", "body": "Pasos"})
    assert (await http.get("/v1/skills/ads-ugc")).json()["card"]["category"] == "anuncios"
    card = {"summary": "x", "examples": ["a", "a", " "], "showcase": ["gen-1"]}
    put = await http.put(
        "/v1/skills/ads-ugc", json={"slug": "ads-ugc", "description": "Otra", "body": "P", "card": card}
    )
    assert put.json()["card"] == {"summary": "x", "examples": ["a"], "showcase": ["gen-1"]}
    # Sin `showcase` en la ficha, las muestras vigentes se conservan; con lista vacía, se quitan.
    kept = await http.put(
        "/v1/skills/ads-ugc",
        json={"slug": "ads-ugc", "description": "Otra", "body": "P", "card": {"summary": "y"}},
    )
    assert kept.json()["card"] == {"summary": "y", "showcase": ["gen-1"]}
    cleared = await http.put(
        "/v1/skills/ads-ugc",
        json={"slug": "ads-ugc", "description": "O", "body": "P", "card": {"summary": "y", "showcase": []}},
    )
    assert cleared.json()["card"] == {"summary": "y"}
    await http.put(
        "/v1/skills/ads-ugc", json={"slug": "ads-ugc", "description": "O", "body": "P", "card": card}
    )
    shown = await http.post("/v1/skills/ads-ugc/showcase", json={"add": ["gen-2", "gen-1"], "remove": []})
    assert shown.json() == {"slug": "ads-ugc", "showcase": ["gen-1", "gen-2"]}
    shown = await http.post("/v1/skills/ads-ugc/showcase", json={"remove": ["gen-1"]})
    assert shown.json()["showcase"] == ["gen-2"]
    assert (await http.get("/v1/skills/ads-ugc")).json()["card"] == {
        "summary": "x",
        "examples": ["a"],
        "showcase": ["gen-2"],
    }
    # Ficha y muestras viven aparte: editar una no pisa la otra.
    await http.put(
        "/v1/skills/ads-ugc",
        json={"slug": "ads-ugc", "description": "O", "body": "P", "card": {"summary": "z"}},
    )
    shown = await http.post("/v1/skills/ads-ugc/showcase", json={"add": ["gen-3"]})
    assert shown.json()["showcase"] == ["gen-2", "gen-3"]
    assert (await http.get("/v1/skills/ads-ugc")).json()["card"] == {
        "summary": "z",
        "showcase": ["gen-2", "gen-3"],
    }
    await http.post("/v1/skills/ads-ugc/showcase", json={"remove": ["gen-3"]})
    await http.put(
        "/v1/skills/ads-ugc",
        json={
            "slug": "ads-ugc",
            "description": "O",
            "body": "P",
            "card": {"summary": "x", "examples": ["a"]},
        },
    )
    over = await http.post("/v1/skills/ads-ugc/showcase", json={"add": [f"g{i}" for i in range(6)]})
    assert over.json()["error"]["code"] == "too_many_showcase"
    bad = await http.put(
        "/v1/skills/ads-ugc",
        json={"slug": "ads-ugc", "description": "O", "body": "P", "card": {"category": "nada"}},
    )
    assert bad.json()["error"]["code"] == "invalid_category"
    listed = {s["slug"]: s for s in (await http.get("/v1/skills")).json()["skills"]}
    assert listed["ads-ugc"]["card"]["showcase"] == ["gen-2"]
    # Las incluidas traen su ficha.
    assert listed["tratamiento"]["card"]["summary"] and listed["tratamiento"]["card"]["examples"]
    # La ficha no llega al agente.
    chat = (await http.post("/v1/chats", json={})).json()
    await send(http, chat["id"], "/ads-ugc anuncio")
    sent = json.dumps(claude.requests[-1])
    assert "gen-1" not in sent and "anuncios" not in sent
