"""Catálogo de endpoints de Higgsfield con sus JSON Schema (generado por `hf-studio sync-catalog`)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from jsonschema import Draft202012Validator, FormatChecker

CATALOG_PATH = Path(__file__).with_name("catalog.json")

_formats = FormatChecker()

# Ids que cambiaron: los que Higgsfield renombró (2026-10: corrigió la errata «higgsfiled») y los de tienda que
# Higgsfield empezó a vender. Presets propios, Spaces e historial guardados con el id viejo siguen funcionando; se
# resuelven al nuevo y se envían con él.
ALIASES = {
    "higgsfiled/genjutsu/motion-transfer/v1.0": "higgsfield/genjutsu/motion-transfer/v1.0",
    "higgsfiled/genjutsu/object-swap/v1.0": "higgsfield/genjutsu/object-swap/v1.0",
    # Seedream 5.0 Pro era modelo de tienda hasta que Higgsfield lo publicó (2026-11-19).
    "bytedance/seedream-5.0-pro/text-to-image": "bytedance/seedream/v5.0/pro/text-to-image",
    "bytedance/seedream-5.0-pro/edit": "bytedance/seedream/v5.0/pro/edit",
    # Muse Image y Muse Video de APIMart pasaron a ser Muse 2 con los mismos ids (2026-12-17): `store/muse2.py`.
    "muse/muse-image/text-to-image": "meta/muse-image-2/text-to-image",
    "muse/muse-image/edit": "meta/muse-image-2/edit",
    "muse/muse-video/text-to-video": "meta/muse-video-2/text-to-video",
    "muse/muse-video/reference-to-video": "meta/muse-video-2/reference-to-video",
}


@_formats.checks("uri", raises=ValueError)
def _is_public_url(value: object) -> bool:
    # La API exige URLs públicas; asset:// y rutas locales se rechazan antes de gastar un envío.
    if not isinstance(value, str):
        return True
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("must be a public http(s) URL; upload local files with POST /v1/uploads")
    return True


class Catalog:
    def __init__(self, data: dict):
        self.synced_at: str = data["synced_at"]
        self.models: dict[str, dict] = {m["id"]: m for m in data["models"]}
        # Herramientas locales de HF Studio (fotograma, combinar, mezclar): modelos propios, gratis.
        # y nodos de audio de ElevenLabs para Spaces (voz, efecto, música).
        # y el nodo Assistant (Claude) para Spaces.
        from .editing_room import EXPORT_NODE
        from .factory import FACTORY_NODE
        from .katana_edit import KATANA_EDIT_NODE
        from .space_assistant import ASSISTANT_NODE
        from .space_audio import AUDIO_NODES
        from .space_tools import TOOLS
        from .store import models as store_models

        for tool_id, tool in {
            **TOOLS,
            **AUDIO_NODES,
            ASSISTANT_NODE["id"]: ASSISTANT_NODE,
            FACTORY_NODE["id"]: FACTORY_NODE,
            KATANA_EDIT_NODE["id"]: KATANA_EDIT_NODE,
            EXPORT_NODE["id"]: EXPORT_NODE,
        }.items():
            self.models.setdefault(tool_id, tool)
        # Modelos que solo venden APIMart y KIE (`store: True`): si Higgsfield publica el mismo id, gana el suyo.
        for model_id, model in store_models().items():
            self.models.setdefault(model_id, model)
        self._validators = {
            mid: Draft202012Validator(m["input_schema"], format_checker=_formats)
            for mid, m in self.models.items()
        }

    def get(self, model_id: str) -> dict | None:
        model_id = model_id.strip("/")
        return self.models.get(ALIASES.get(model_id, model_id))

    def search(
        self, capability: str | None = None, output: str | None = None, query: str | None = None
    ) -> list[dict]:
        q = (query or "").lower()
        return [
            m
            for m in self.models.values()
            if (not capability or capability in m["capabilities"])
            and (not output or m["output"] == output)
            and (not q or q in m["id"].lower() or q in m["title"].lower())
        ]

    def validate(self, model_id: str, arguments: dict) -> list[dict]:
        """Devuelve los errores de validación como `[{path, message}]`; lista vacía si es válido."""
        errors = sorted(
            self._validators[ALIASES.get(model_id, model_id)].iter_errors(arguments),
            key=lambda e: list(e.absolute_path),
        )
        return [
            {
                "path": "/".join(str(p) for p in e.absolute_path) or "(root)",
                "message": f"{e.message}: {e.cause}" if e.cause else e.message,
            }
            for e in errors
        ]


@lru_cache
def get_catalog() -> Catalog:
    return Catalog(json.loads(CATALOG_PATH.read_text(encoding="utf-8")))
