"""Skills de Supercomputer: instrucciones reutilizables en Markdown, en el formato SKILL.md de Claude.

Un SKILL.md empieza con un frontmatter YAML (`name`, `description`) y sigue con las instrucciones. En
Supercomputer se llaman escribiendo `/nombre` en el mensaje (el agente recibe su contenido junto al mensaje) o
el agente las carga solo con la herramienta `use_skill` cuando su descripción encaja con lo que se pide.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import yaml

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
MAX_BODY = 150_000  # caracteres: una skill larga llena el contexto en cada vuelta que la usa
MAX_DESCRIPTION = 1_000
FILE_PATH = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*){0,4}$")
FILE_TYPES = (".md", ".txt", ".json", ".csv", ".yaml", ".yml")
MAX_FILE = 150_000
MAX_FILES = 100
MAX_FILES_TOTAL = 2_000_000
MENTION = re.compile(r"(?:^|(?<=\s))/([a-z0-9][a-z0-9-]{0,62})(?=$|[\s.,;:!?)])")
MAX_INVOKED = 3
# Ficha de la skill para la galería de /skills: para qué sirve, categoría, pedidos de ejemplo y generaciones de
# muestra. No llega al agente (él lee la descripción y el cuerpo).
CATEGORIES = ("cine", "anuncios", "personajes", "producto", "video", "audio", "redes", "otros")
MAX_SUMMARY = 300
MAX_EXAMPLES = 8
MAX_EXAMPLE = 500
MAX_SHOWCASE = 6


class SkillError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:63].strip("-")
    return slug


def check(slug: str, description: str, body: str) -> tuple[str, str, str]:
    """Valida y limpia una skill; devuelve (slug, descripción, cuerpo)."""
    slug, description, body = slug.strip(), " ".join(description.split()), body.strip()
    if not SLUG.match(slug):
        raise SkillError(
            422, "invalid_slug", "The name must be lowercase letters, digits and dashes (e.g. ads-ugc)"
        )
    if not description:
        raise SkillError(422, "missing_description", "Describe when to use the skill")
    if len(description) > MAX_DESCRIPTION:
        raise SkillError(
            422, "description_too_long", f"The description is limited to {MAX_DESCRIPTION} characters"
        )
    if not body:
        raise SkillError(422, "missing_body", "The skill has no instructions")
    if len(body) > MAX_BODY:
        raise SkillError(422, "body_too_long", f"A skill is limited to {MAX_BODY:,} characters")
    return slug, description, body


def check_files(files: dict[str, str] | None) -> dict[str, str]:
    """Archivos de referencia: rutas relativas de texto (sin `..`), con límites de tamaño y cantidad."""
    clean: dict[str, str] = {}
    for path, content in (files or {}).items():
        path = path.strip().lstrip("./")
        if path == "SKILL.md":
            continue  # es el cuerpo de la skill
        if not FILE_PATH.match(path) or ".." in path.split("/") or not path.endswith(FILE_TYPES):
            raise SkillError(
                422, "invalid_file", f"Skill files are text files with a relative path: {path!r}"
            )
        if not isinstance(content, str) or len(content) > MAX_FILE:
            raise SkillError(422, "file_too_long", f"{path} is limited to {MAX_FILE:,} characters")
        clean[path] = content
    if len(clean) > MAX_FILES or sum(len(v) for v in clean.values()) > MAX_FILES_TOTAL:
        raise SkillError(
            422, "too_many_files", f"A skill takes up to {MAX_FILES} files and {MAX_FILES_TOTAL:,} characters"
        )
    return clean


def check_card(card: dict | None) -> dict:
    """Valida la ficha: `summary`, `category` (una de CATEGORIES), `examples` (pedidos) y `showcase` (ids de
    generaciones). Devuelve solo los campos con valor."""
    card = card or {}
    if not isinstance(card, dict):
        raise SkillError(422, "invalid_card", "The card must be an object")
    clean: dict = {}
    summary = " ".join(str(card.get("summary") or "").split())
    if len(summary) > MAX_SUMMARY:
        raise SkillError(422, "summary_too_long", f"The summary is limited to {MAX_SUMMARY} characters")
    if summary:
        clean["summary"] = summary
    category = str(card.get("category") or "").strip().lower()
    if category and category not in CATEGORIES:
        raise SkillError(422, "invalid_category", f"The category must be one of {', '.join(CATEGORIES)}")
    if category:
        clean["category"] = category
    for key, limit, size in (("examples", MAX_EXAMPLES, MAX_EXAMPLE), ("showcase", MAX_SHOWCASE, 64)):
        items = card.get(key) or []
        if not isinstance(items, list) or not all(isinstance(x, str) for x in items):
            raise SkillError(422, f"invalid_{key}", f"{key} must be a list of strings")
        items = list(dict.fromkeys(x.strip() for x in items if x.strip()))
        if len(items) > limit or any(len(x) > size for x in items):
            raise SkillError(422, f"too_many_{key}", f"{key}: up to {limit} items of {size} characters")
        if items:
            clean[key] = items
    return clean


def _split(text: str) -> tuple[dict, str]:
    text = text.lstrip("﻿")
    match = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)(.*)$", text, re.DOTALL)
    if not match:
        raise SkillError(422, "no_frontmatter", "A SKILL.md starts with --- name: … description: … ---")
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise SkillError(422, "bad_frontmatter", f"The frontmatter is not valid YAML: {exc}") from exc
    if not isinstance(meta, dict):
        raise SkillError(422, "bad_frontmatter", "The frontmatter must have name and description")
    return meta, match.group(2)


def parse_skill_md(text: str) -> tuple[str, str, str]:
    """(slug, descripción, cuerpo) de un SKILL.md: frontmatter con `name` y `description` y el resto como cuerpo."""
    meta, body = _split(text)
    name, description = str(meta.get("name") or ""), str(meta.get("description") or "")
    return check(slugify(name), description, body)


def parse_card(text: str) -> dict:
    """Ficha opcional del frontmatter de un SKILL.md (`summary`, `category`, `examples`); vacía si no la trae o
    si no es válida (una ficha mala no impide importar la skill)."""
    try:
        meta, _ = _split(text)
        return check_card({k: meta.get(k) for k in ("summary", "category", "examples")})
    except SkillError:
        return {}


def invoked(text: str, known: set[str]) -> list[str]:
    """Skills que el mensaje llama con /nombre (solo las que existen, en orden y sin repetir, hasta 3)."""
    found: list[str] = []
    for slug in MENTION.findall(text):
        if slug in known and slug not in found:
            found.append(slug)
    return found[:MAX_INVOKED]


def skill_block(slug: str, body: str, files: list[str] | None = None) -> str:
    listing = ""
    if files:
        listing = (
            "\n\nFiles of this skill (read one with read_skill_file when the instructions point to it):\n"
        )
        listing += "\n".join(f"- {f}" for f in files)
    return f'<skill name="{slug}">\n{body}{listing}\n</skill>'


BUILTIN_DIR = Path(__file__).with_name("builtin_skills")


def builtin() -> dict[str, tuple[str, str, dict[str, str], dict]]:
    """Skills que trae HF Studio: `{slug: (descripción, cuerpo, archivos, ficha)}` desde builtin_skills/<carpeta>/."""
    found: dict[str, tuple[str, str, dict[str, str], dict]] = {}
    for main in sorted(BUILTIN_DIR.glob("*/SKILL.md")):
        text = main.read_text(encoding="utf-8")
        slug, description, body = parse_skill_md(text)
        files = {
            f.relative_to(main.parent).as_posix(): f.read_text(encoding="utf-8")  # con / también en Windows
            for f in sorted(main.parent.rglob("*"))
            if f.is_file() and f != main and f.suffix in FILE_TYPES
        }
        found[slug] = (description, body, check_files(files), parse_card(text))
    return found


# Versiones anteriores de las skills incluidas (`digest` de lo que se instaló). Una copia que sigue igual a una de
# ellas no la editó nadie: se pone al día. Al cambiar una skill ya publicada, añade aquí la huella de la anterior.
SUPERSEDED: dict[str, set[str]] = {
    "escena-anime": {
        "97868397153d6dc3c77552fd09ee82ab608241dcda713d8f1e6a100de471d862",
        "a571a12a97f57f186461e70c1509e153168568d554e72ac0c1143d7c79650610",
        "7bc2d6ae3bae39f153d5c3411a95591a4ffc4c9724d78f2b71f016534a2146c9",
    },
}


def digest(description: str, body: str, files: dict[str, str] | None) -> str:
    content = json.dumps([description, body, files or {}], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(content.encode()).hexdigest()


def outdated(slug: str, description: str, body: str, files: dict[str, str] | None) -> bool:
    """La copia instalada es una versión anterior de HF Studio, sin cambios del usuario."""
    return digest(description, body, files) in SUPERSEDED.get(slug, ())


def unseeded(storage_dir: Path) -> tuple[list[str], Path]:
    """Skills incluidas que esta instalación aún no recibió. Se instalan una sola vez: si el usuario borra una, no
    vuelve al reiniciar (la lista de las ya instaladas vive en `storage_dir/skills_seeded.json`)."""
    marker = Path(storage_dir) / "skills_seeded.json"
    try:
        done = set(json.loads(marker.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        done = set()
    return [slug for slug in builtin() if slug not in done], marker


def mark_seeded(marker: Path, slugs: list[str]) -> None:
    try:
        done = set(json.loads(marker.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        done = set()
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(sorted(done | set(slugs))), "utf-8")
