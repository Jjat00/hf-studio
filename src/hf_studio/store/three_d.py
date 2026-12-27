"""Modelos 3D (malla GLB desde una imagen o un texto). Solo los vende fal.ai: Higgsfield, APIMart y KIE no tienen 3D.

Fuentes (revisadas el 2026-12-04; el precio y el esquema salen del `llms.txt` de cada modelo):
- Trellis 2, `fal-ai/trellis-2` (https://fal.ai/models/fal-ai/trellis-2/llms.txt): `image_url`, `resolution`
  512/1024/1536 (0,25 / 0,30 / 0,35 USD), `texture_size`, `decimation_target`, `remesh`, `seed`. Salida `model_glb`.
- Hunyuan3D 3.1 Pro, `fal-ai/hunyuan-3d/v3.1/pro/image-to-3d`: `input_image_url` y vistas opcionales (atrás,
  izquierda, derecha), `generate_type` Normal/Geometry, `enable_pbr`, `face_count`. 0,50 USD con textura y 0,30 solo
  geometría; PBR, vistas extra y número de caras propio suman 0,20 cada uno. Salida `model_glb`, `thumbnail` y `model_urls`.
- Hunyuan3D 3 de texto, `fal-ai/hunyuan3d-v3/text-to-3d`: `prompt` (hasta 1024 caracteres), `generate_type`
  Normal 0,50 / LowPoly 0,60 / Geometry 0,30, `enable_pbr` y `face_count` +0,20 cada uno, `polygon_type`.
- Tripo H3.1, `tripo3d/h3.1/image-to-3d`: `image_url`, `texture`, `pbr`, `texture_quality` y `geometry_quality`
  standard/detailed, `face_limit`, `quad`, `model_seed`. Sin textura 0,20, con textura 0,30, textura HD 0,40;
  geometría detallada +0,20 y malla de cuadriláteros +0,05 (que devuelve FBX en vez de GLB).
- Tripo H3.1 de texto, `tripo3d/h3.1/text-to-3d`: `prompt`, `negative_prompt` y los mismos campos que el de imagen.
  Sin textura 0,10, con textura 0,20, textura HD 0,30; mismos recargos.
- Meshy 7.1 de texto, `fal-ai/meshy/v7.1/text-to-3d`: `prompt` (hasta 600 caracteres), `mode` preview/full,
  `topology`, `target_polycount`, `symmetry_mode`, `enable_pbr`, `pose_mode`, `texture_prompt`, `seed`. Solo
  geometría (preview) 0,80 USD, con texturas (full) 1,20. No se exponen el rigging ni la animación (+0,20 y +0,12)
  ni `geometry_resolution` (la página no dice si el 4K cobra más).

- Hunyuan3D 3.6 (lo más nuevo de Tencent, 2026-11), `hunyuan-3d/v3.6/image-to-3d` y `.../text-to-3d`: con textura
  (Normal) 1,30 la imagen y 1,40 el texto; solo geometría 0,50 y 0,60; la imagen con vistas extra (`view_images`,
  lista de `{view, image_url}`) cuesta 1,70, o 0,50 sin textura; las texturas 8K suman 0,10. `face_count` hasta 2M, `texture_resolution` 2k/4k/8k,
  `enable_pbr`, `seamless_texture`; el de texto además `style`.
- Tripo H3.5 (2026-12), `tripo3d/h3.5/image-to-3d` y `.../text-to-3d`: sin textura 0,30, textura estándar 0,40,
  detallada 0,50, extrema (8K) 0,60; geometría detallada +0,15. Sin malla de cuadriláteros.
- Meshy 7.1 de imagen, `meshy/v7.1/image-to-3d`: `should_texture` (0,80 sin textura, 1,20 con), `topology`,
  `target_polycount`, `symmetry_mode`, `enable_pbr`, `pose_mode`, `texture_prompt`.
Se conservan las versiones anteriores más baratas (Hunyuan3D 3.1 y 3, Tripo H3.1): las nuevas cuestan más.

- Meshy 7.5 (2026-12), `meshy/v7.5/image-to-3d`, `.../text-to-3d` y `.../multi-image-to-3d` (1 a 4 fotos del mismo
  objeto): sin textura 0,80, con textura 2K o 4K 1,20, con 8K 1,40; geometría Ultra (`geometry_resolution` 2k o 4k)
  +0,20. `topology` y `target_polycount` solo actúan con `should_remesh`, que se enciende si se piden. No se exponen
  el low-poly, el rigging ni la animación.
- Tripo H3.5 multivista, `tripo3d/h3.5/multiview-to-3d`: `image_urls` de 2 a 4 en orden fijo [frente, izquierda, atrás,
  derecha]; mismos precios que H3.5.
- Seed3D 3.0 de ByteDance, `bytedance/seed3d/v3`: `image_url` y hasta cinco vistas más, `geometry_quality` low 0,168 /
  medium 0,216 / high 0,408 / xhigh 0,504 / ultra 2,184, más la textura 0,288 (4K) o 0,432 (8K). KIE también lo vende,
  pero entrega un ZIP en vez de un GLB: no se ofrece ahí.
- Meshy T3 Preview (revisado el 2026-12-26), `meshy/t3-preview/image-to-3d` y `.../text-to-3d`: malla low-poly limpia, de
  cuadriláteros (100 a 15.000 caras) o triángulos (hasta 30.000). Sin textura 0,40, con textura 2K o 4K 0,80, con 8K 1,00.
  Los cuadriláteros solo se conservan en OBJ y FBX: el GLB que guarda HF Studio los parte en triángulos. No se exponen el
  rigging ni la animación (+0,20 y +0,12): HF Studio guarda una sola malla.
fal.ai retira Hunyuan3D 3.1 Pro el 2027-02-08; su reemplazo es Hunyuan3D 3.6.

El precio de cada modelo es el de su página (revisadas todas el 2026-12-27: ese día cambiaron las de Hunyuan3D 3, 3.1 y
3.6 sin que se moviera la API de precios, que solo da la unidad de facturación). La API de precios de fal (`fetch_prices`) da un
precio unitario por endpoint, que desde 2026-12 suele ser el de su unidad de facturación (0,01 por crédito) y no el de
un modelo: si ese número ya no es uno de los conocidos (fal lo cambió o la cuenta tiene otra tarifa), la cotización
queda desconocida en vez de inventar el recargo.
"""

from __future__ import annotations

from typing import Any

from ..providers.routes import Route, Spec, unsupported
from ._common import choice, model, prompt, url, urls

P = "fal"
NOTE = "Only fal.ai sells it (not Higgsfield, APIMart or KIE). Returns a GLB 3D model."
TRELLIS = "fal-ai/trellis-2"
HUNYUAN_IMAGE = "fal-ai/hunyuan-3d/v3.1/pro/image-to-3d"
HUNYUAN_TEXT = "fal-ai/hunyuan3d-v3/text-to-3d"
TRIPO = "tripo3d/h3.1/image-to-3d"
TRIPO_TEXT = "tripo3d/h3.1/text-to-3d"
MESHY_TEXT = "meshy/v7.1/text-to-3d"
MESHY_IMAGE = "meshy/v7.1/image-to-3d"
HUNYUAN36_IMAGE = "hunyuan-3d/v3.6/image-to-3d"
HUNYUAN36_TEXT = "hunyuan-3d/v3.6/text-to-3d"
TRIPO35_IMAGE = "tripo3d/h3.5/image-to-3d"
TRIPO35_TEXT = "tripo3d/h3.5/text-to-3d"
TRIPO35_VIEWS = "tripo3d/h3.5/multiview-to-3d"
MESHY75_IMAGE = "meshy/v7.5/image-to-3d"
MESHY75_TEXT = "meshy/v7.5/text-to-3d"
MESHY75_MULTI = "meshy/v7.5/multi-image-to-3d"
SEED3D = "bytedance/seed3d/v3"
MESHY_T3_IMAGE = "meshy/t3-preview/image-to-3d"
MESHY_T3_TEXT = "meshy/t3-preview/text-to-3d"
# El precio unitario que da la API de fal debe ser una cifra de la página del modelo o su unidad de facturación.
DOCUMENTED = {
    TRELLIS: (0.05, 0.25, 0.30, 0.35),
    HUNYUAN_IMAGE: (0.02, 0.30, 0.50),
    HUNYUAN_TEXT: (0.02, 0.30, 0.50, 0.60),
    TRIPO: (0.01, 0.20, 0.30, 0.40),
    TRIPO_TEXT: (0.01, 0.10, 0.20, 0.30),
    MESHY_TEXT: (0.80, 1.20),
    MESHY_IMAGE: (0.80, 1.20),
    HUNYUAN36_IMAGE: (0.02, 0.50, 1.30, 1.70),
    HUNYUAN36_TEXT: (0.02, 0.60, 1.40),
    TRIPO35_IMAGE: (0.01, 0.30, 0.40, 0.50, 0.60),
    TRIPO35_TEXT: (0.01, 0.30, 0.40, 0.50, 0.60),
    TRIPO35_VIEWS: (0.01, 0.30, 0.40, 0.50, 0.60),
    MESHY75_IMAGE: (0.80,),
    MESHY75_TEXT: (0.80,),
    MESHY75_MULTI: (0.80,),
    SEED3D: (0.012,),
    MESHY_T3_IMAGE: (0.40, 0.80, 1.00),
    MESHY_T3_TEXT: (0.40, 0.80, 1.00),
}
SEED3D_GEOMETRY = {"low": 0.168, "medium": 0.216, "high": 0.408, "xhigh": 0.504, "ultra": 2.184}
SEED3D_SIDES = ("back", "left", "right", "top", "bottom")
SEED3D_TEXTURE = {"4k": 0.288, "8k": 0.432}
VIEWS = ("back_image_url", "left_image_url", "right_image_url")


def _boolean(default: bool, description: str) -> dict[str, Any]:
    return {"type": "boolean", "default": default, "description": description}


def _integer(minimum: int, maximum: int, description: str) -> dict[str, Any]:
    return {"type": "integer", "minimum": minimum, "maximum": maximum, "description": description}


def _models() -> list[dict[str, Any]]:
    return [
        model(
            "microsoft/trellis-2/image-to-3d",
            name="Trellis 2",
            workflow="Image to 3D",
            family="trellis-2",
            output="3d",
            capabilities=["image-to-3d"],
            properties={
                "image_url": url("Photo or render of one object, ideally on a plain background."),
                "resolution": choice(
                    [512, 1024, 1536], 1024, "Detail of the mesh: higher is slower and costs more."
                ),
                "texture_size": choice([1024, 2048, 4096], 2048, "Resolution of the baked texture."),
                "decimation_target": _integer(
                    5000, 2000000, "Target vertex count (default 500k; 20k-50k for web or mobile)."
                ),
                "remesh": _boolean(True, "Rebuild cleaner triangles (better for animation or 3D printing)."),
                "seed": _integer(0, 2147483647, "Same seed and input give the same model."),
            },
            required=["image_url"],
            docs_url="https://fal.ai/models/fal-ai/trellis-2",
            summary="Turns one image into a textured 3D model (GLB) with Microsoft Trellis 2 through fal.ai.",
            notes=[NOTE, "$0.25 at 512, $0.30 at 1024 and $0.35 at 1536."],
        ),
        model(
            "tencent/hunyuan3d-3.1/image-to-3d",
            name="Hunyuan3D 3.1 Pro",
            workflow="Image to 3D",
            family="hunyuan3d-3.1",
            output="3d",
            capabilities=["image-to-3d", "image-references"],
            properties={
                "image_url": url(
                    "Front view: JPG, PNG or WEBP, 128 to 5000 px, up to 8 MB, one object filling most of it."
                ),
                "back_image_url": url("Optional back view (adds $0.20 with any other extra view)."),
                "left_image_url": url("Optional left view."),
                "right_image_url": url("Optional right view."),
                "generate_type": choice(
                    ["Normal", "Geometry"], "Normal", "Normal: textured. Geometry: untextured white model."
                ),
                "enable_pbr": _boolean(False, "Metallic, roughness and normal maps (+$0.20; textured only)."),
                "face_count": _integer(
                    40000, 1500000, "Target polygon count; leave empty for 500k (a custom count adds $0.20)."
                ),
            },
            required=["image_url"],
            docs_url="https://fal.ai/models/fal-ai/hunyuan-3d/v3.1/pro/image-to-3d",
            summary="Turns one image (and optional side views) into a 3D model (GLB) with Tencent Hunyuan3D 3.1 Pro through fal.ai.",
            notes=[
                NOTE,
                "$0.50 textured, $0.30 geometry only; PBR, extra views and a custom face count add $0.20 each.",
                "fal.ai retires it on 2027-02-08: use Hunyuan3D 3.6 after that.",
                "Also returns a preview image.",
            ],
        ),
        model(
            "tencent/hunyuan3d-3/text-to-3d",
            name="Hunyuan3D 3",
            workflow="Text to 3D",
            family="hunyuan3d-3",
            output="3d",
            capabilities=["text-to-3d"],
            properties={
                "prompt": prompt(1024, "The object to model."),
                "generate_type": choice(
                    ["Normal", "LowPoly", "Geometry"],
                    "Normal",
                    "Normal: textured ($0.50). LowPoly: fewer polygons ($0.60). Geometry: untextured ($0.30).",
                ),
                "polygon_type": choice(
                    ["triangle", "quadrilateral"], "triangle", "Polygon type (LowPoly only)."
                ),
                "enable_pbr": _boolean(False, "Metallic, roughness and normal maps (+$0.20)."),
                "face_count": _integer(
                    40000, 1500000, "Target polygon count; leave empty for 500k (a custom count adds $0.20)."
                ),
            },
            required=["prompt"],
            docs_url="https://fal.ai/models/fal-ai/hunyuan3d-v3/text-to-3d",
            summary="Creates a 3D model (GLB) from a description with Tencent Hunyuan3D 3 through fal.ai.",
            notes=[NOTE, "Also returns a preview image."],
        ),
        model(
            "tripo/h3.1/image-to-3d",
            name="Tripo H3.1",
            workflow="Image to 3D",
            family="tripo-h3.1",
            output="3d",
            capabilities=["image-to-3d"],
            properties={
                "image_url": url("Photo or render of one object."),
                "texture": _boolean(True, "Paint the model ($0.30 instead of $0.20)."),
                "pbr": _boolean(True, "PBR materials (turns texture on)."),
                "texture_quality": choice(
                    ["standard", "detailed"], "standard", "Detailed: HD textures ($0.40 in total)."
                ),
                "geometry_quality": choice(
                    ["standard", "detailed"], "standard", "Detailed geometry adds $0.20."
                ),
                "face_limit": _integer(1000, 2000000, "Target face count; empty lets the model decide."),
                "quad": _boolean(False, "Quad mesh (+$0.05); the file is FBX instead of GLB."),
                "seed": _integer(0, 2147483647, "Seed for the geometry."),
            },
            required=["image_url"],
            docs_url="https://fal.ai/models/tripo3d/h3.1/image-to-3d",
            summary="Turns one image into a 3D model (GLB) with Tripo H3.1 through fal.ai.",
            notes=[
                NOTE,
                "$0.20 untextured, $0.30 textured, $0.40 with HD textures; detailed geometry +$0.20, quad +$0.05.",
            ],
        ),
        *_low_poly(),
        *_latest(),
        *_newest(),
        model(
            "tripo/h3.1/text-to-3d",
            name="Tripo H3.1",
            workflow="Text to 3D",
            family="tripo-h3.1",
            output="3d",
            capabilities=["text-to-3d"],
            properties={
                "prompt": prompt(1024, "The object to model."),
                "negative_prompt": {"type": "string", "maxLength": 1024, "description": "What to avoid."},
                "texture": _boolean(True, "Paint the model ($0.20 instead of $0.10)."),
                "pbr": _boolean(True, "PBR materials (turns texture on)."),
                "texture_quality": choice(
                    ["standard", "detailed"], "standard", "Detailed: HD textures ($0.30 in total)."
                ),
                "geometry_quality": choice(
                    ["standard", "detailed"], "standard", "Detailed geometry adds $0.20."
                ),
                "face_limit": _integer(1000, 2000000, "Target face count; empty lets the model decide."),
                "quad": _boolean(False, "Quad mesh (+$0.05); the file is FBX instead of GLB."),
                "seed": _integer(0, 2147483647, "Seed for the geometry."),
            },
            required=["prompt"],
            docs_url="https://fal.ai/models/tripo3d/h3.1/text-to-3d",
            summary="Creates a 3D model (GLB) from a description with Tripo H3.1 through fal.ai.",
            notes=[
                NOTE,
                "$0.10 untextured, $0.20 textured, $0.30 with HD textures; detailed geometry +$0.20, quad +$0.05.",
            ],
        ),
        model(
            "meshy/v7.1/text-to-3d",
            name="Meshy 7.1",
            workflow="Text to 3D",
            family="meshy-7.1",
            output="3d",
            capabilities=["text-to-3d"],
            properties={
                "prompt": prompt(600, "The object to model."),
                "mode": choice(
                    ["full", "preview"], "full", "full: textured ($1.20). preview: geometry only ($0.80)."
                ),
                **_meshy_fields(),
                "seed": _integer(0, 2147483647, "Same seed and prompt usually give the same model."),
            },
            required=["prompt"],
            docs_url="https://fal.ai/models/meshy/v7.1/text-to-3d",
            summary="Creates a detailed 3D model (GLB) from a description with Meshy 7.1 through fal.ai.",
            notes=[NOTE, "$1.20 textured, $0.80 geometry only.", "Also returns a preview image."],
        ),
    ]


def _hunyuan36_fields() -> dict[str, Any]:
    return {
        "generate_type": choice(
            ["Normal", "Geometry"], "Normal", "Normal: textured. Geometry: untextured and much cheaper."
        ),
        "face_count": _integer(1000, 2000000, "Target face count (default 2M)."),
        "enable_pbr": _boolean(False, "Metallic, roughness and normal maps (textured only)."),
        "texture_resolution": choice(["2k", "4k", "8k"], "4k", "Texture resolution (textured only)."),
        "seamless_texture": _boolean(False, "Fewer texture seams instead of more detail."),
    }


def _tripo35_fields() -> dict[str, Any]:
    return {
        "texture": _boolean(True, "Paint the model ($0.40 instead of $0.30)."),
        "pbr": _boolean(True, "PBR materials (turns texture on)."),
        "texture_quality": choice(
            ["standard", "detailed", "extreme"],
            "standard",
            "standard $0.40, detailed $0.50, extreme (8K) $0.60.",
        ),
        "geometry_quality": choice(["standard", "detailed"], "standard", "Detailed geometry adds $0.15."),
        "face_limit": _integer(
            1000,
            5000000,
            "Target face count, up to 2M (5M with detailed geometry); empty lets the model decide.",
        ),
        "seed": _integer(0, 2147483647, "Seed for the geometry."),
    }


def _meshy_fields() -> dict[str, Any]:
    return {
        "topology": choice(["triangle", "quad"], "triangle", "Quad for smooth surfaces."),
        "target_polycount": _integer(100, 300000, "Target polygon count (default 30000)."),
        "symmetry_mode": choice(["auto", "on", "off"], "auto", "Symmetry of the model."),
        "enable_pbr": _boolean(False, "Metallic, roughness and normal maps (textured only)."),
        "pose_mode": choice(["", "a-pose", "t-pose"], "", "Pose for characters (empty: none)."),
        "texture_prompt": {
            "type": "string",
            "maxLength": 800,
            "description": "Extra guidance for the textures (textured only).",
        },
    }


def _meshy75_fields() -> dict[str, Any]:
    fields = _meshy_fields()
    fields.pop("symmetry_mode")  # el de texto no lo tiene
    fields["topology"] = choice(
        ["triangle", "quad"], "triangle", "Quad for smooth surfaces (remeshes the model)."
    )
    fields["target_polycount"] = _integer(
        100, 300000, "Target polygon count; leave empty to keep the full high-poly mesh."
    )
    return {
        **fields,
        "texture_resolution": choice(
            ["2k", "4k", "8k"], "2k", "Texture size; 8k adds $0.20 (textured only)."
        ),
        "geometry_resolution": choice(
            ["standard", "2k", "4k"], "standard", "2k and 4k (Ultra geometry) add $0.20."
        ),
    }


def _low_poly() -> list[dict[str, Any]]:
    """Meshy T3 Preview: mallas ligeras para juegos y web (2026-12-26)."""
    fields = _meshy_fields()
    shared = {
        "should_texture": _boolean(True, "Paint the model ($0.80 instead of $0.40)."),
        "topology": choice(
            ["quad", "triangle"], "quad", "Quad follows the shape with edge loops (triangles in the GLB)."
        ),
        "target_polycount": _integer(
            100,
            30000,
            "Target face count: up to 15000 for quad (default 7500), 30000 for triangle (default 15000).",
        ),
        "texture_resolution": choice(
            ["2k", "4k", "8k"], "2k", "Texture size; 8k adds $0.20 (textured only)."
        ),
        **{k: fields[k] for k in ("enable_pbr", "pose_mode", "texture_prompt")},
    }
    common = {
        "name": "Meshy T3 Preview", "family": "meshy-t3", "output": "3d",
        "notes": [NOTE, ("Clean low-poly meshes for games and the web. $0.40 untextured, $0.80 textured (2K or 4K), "
                        "$1.00 with 8K textures.")],
    }  # fmt: skip
    return [
        model(
            "meshy/t3-preview/image-to-3d", workflow="Image to 3D", capabilities=["image-to-3d"],
            properties={"image_url": url("JPG, PNG or WEBP of one object."), **shared}, required=["image_url"],
            docs_url="https://fal.ai/models/meshy/t3-preview/image-to-3d",
            summary="One image to a clean low-poly 3D model (GLB) with Meshy T3 Preview, through fal.ai.", **common,
        ),
        model(
            "meshy/t3-preview/text-to-3d", workflow="Text to 3D", capabilities=["text-to-3d"],
            properties={"prompt": prompt(800, "The object to model."), **shared}, required=["prompt"],
            docs_url="https://fal.ai/models/meshy/t3-preview/text-to-3d",
            summary="A description to a clean low-poly 3D model (GLB) with Meshy T3 Preview, through fal.ai.", **common,
        ),
    ]  # fmt: skip


def _latest() -> list[dict[str, Any]]:
    """Novedades del 2026-12-18."""
    symmetry = {"symmetry_mode": _meshy_fields()["symmetry_mode"]}
    textured = {"should_texture": _boolean(True, "Paint the model ($1.20 instead of $0.80).")}
    meshy_note = "$0.80 untextured, $1.20 textured (2K or 4K), $1.40 with 8K textures; Ultra geometry +$0.20."
    meshy = {"name": "Meshy 7.5", "family": "meshy-7.5", "output": "3d", "notes": [NOTE, meshy_note]}
    return [
        model(
            "meshy/v7.5/image-to-3d", workflow="Image to 3D", capabilities=["image-to-3d"],
            properties={"image_url": url("JPG or PNG of one object."), **textured, **_meshy75_fields(), **symmetry},
            required=["image_url"], docs_url="https://fal.ai/models/meshy/v7.5/image-to-3d",
            summary="Meshy's newest model: one image to a high-poly 3D model (GLB) up to 8K textures, through fal.ai.",
            **meshy,
        ),
        model(
            "meshy/v7.5/multi-image-to-3d", workflow="Multi-image to 3D",
            capabilities=["image-to-3d", "image-references"],
            properties={"image_urls": urls(1, 4, "One to four photos of the same object from different angles."),
                        **textured, **_meshy75_fields(), **symmetry},
            required=["image_urls"], docs_url="https://fal.ai/models/meshy/v7.5/multi-image-to-3d",
            summary="Up to four photos of one object to a faithful 3D model (GLB) with Meshy 7.5, through fal.ai.",
            **meshy,
        ),
        model(
            "meshy/v7.5/text-to-3d", workflow="Text to 3D", capabilities=["text-to-3d"],
            properties={"prompt": prompt(800, "The object to model."),
                        "mode": choice(["full", "preview"], "full",
                                       "full: textured ($1.20). preview: geometry only ($0.80)."),
                        **_meshy75_fields()},
            required=["prompt"], docs_url="https://fal.ai/models/meshy/v7.5/text-to-3d",
            summary="Meshy's newest model: a description to a high-poly 3D model (GLB), through fal.ai.",
            **meshy,
        ),
        model(
            "tripo/h3.5/multiview-to-3d", name="Tripo H3.5", workflow="Multiview to 3D", family="tripo-h3.5",
            output="3d", capabilities=["image-to-3d", "image-references"],
            properties={"image_url": url("Front view of the object."), "left_image_url": url("Left view."),
                        "back_image_url": url("Optional back view."),
                        "right_image_url": url("Optional right view (needs the back view too)."), **_tripo35_fields()},
            required=["image_url", "left_image_url"], docs_url="https://fal.ai/models/tripo3d/h3.5/multiview-to-3d",
            summary="Two to four views of one object to a 3D model (GLB) with Tripo H3.5, through fal.ai.",
            notes=[NOTE, "$0.30 untextured, $0.40 / $0.50 / $0.60 textured; detailed geometry +$0.15."],
        ),
        model(
            "bytedance/seed3d-3/image-to-3d", name="Seed3D 3.0", workflow="Image to 3D", family="seed3d-3",
            output="3d", capabilities=["image-to-3d", "image-references"],
            properties={
                "image_url": url("Front view: JPG, PNG or WEBP, 300 to 6000 px, under 30 MB."),
                **{f"{side}_image_url": url(f"Optional {side} view of the same object.") for side in SEED3D_SIDES},
                "geometry_quality": choice(list(SEED3D_GEOMETRY), "medium",
                                           "low $0.168, medium $0.216, high $0.408, xhigh $0.504, ultra $2.184."),
                "texture": _boolean(True, "PBR textures (+$0.288 at 4K, +$0.432 at 8K)."),
                "texture_resolution": choice(["4k", "8k"], "4k", "Texture resolution (textured only)."),
            },
            required=["image_url"], docs_url="https://fal.ai/models/bytedance/seed3d/v3",
            summary="ByteDance's Seed3D 3.0: one image (up to six views) to a 3D model (GLB) with PBR, through fal.ai.",
            notes=["Through fal.ai. Returns a GLB 3D model.",
                   "Geometry $0.168 to $2.184 by quality; textures add $0.288 (4K) or $0.432 (8K). Default: $0.504."],
        ),
    ]  # fmt: skip


def _newest() -> list[dict[str, Any]]:
    """Las versiones más recientes (a 2026-12): mejor calidad, más caras que las anteriores."""
    return [
        model(
            "tencent/hunyuan3d-3.6/image-to-3d",
            name="Hunyuan3D 3.6",
            workflow="Image to 3D",
            family="hunyuan3d-3.6",
            output="3d",
            capabilities=["image-to-3d", "image-references"],
            properties={
                "image_url": url("Front view: JPG, PNG or WEBP, 128 to 5000 px, under 10 MB."),
                "back_image_url": url("Optional back view (any extra view: $2.00 textured, $0.80 geometry)."),
                "left_image_url": url("Optional left view."),
                "right_image_url": url("Optional right view."),
                **_hunyuan36_fields(),
            },
            required=["image_url"],
            docs_url="https://fal.ai/models/hunyuan-3d/v3.6/image-to-3d",
            summary="Tencent's newest 3D model: one image (and optional views) to a detailed textured GLB, through fal.ai.",
            notes=[NOTE, "$1.30 textured ($1.70 with extra views), $0.50 geometry only; 8k textures +$0.10."],
        ),
        model(
            "tencent/hunyuan3d-3.6/text-to-3d",
            name="Hunyuan3D 3.6",
            workflow="Text to 3D",
            family="hunyuan3d-3.6",
            output="3d",
            capabilities=["text-to-3d"],
            properties={
                "prompt": prompt(1024, "The object to model."),
                "style": choice(
                    ["", "cartoon", "sculpture", "cyberpunk", "china_style", "qinghuaci"],
                    "",
                    "Texture style (empty: none).",
                ),
                **_hunyuan36_fields(),
            },
            required=["prompt"],
            docs_url="https://fal.ai/models/hunyuan-3d/v3.6/text-to-3d",
            summary="Tencent's newest 3D model: a description to a detailed textured GLB, through fal.ai.",
            notes=[NOTE, "$1.40 textured, $0.60 geometry only; 8k textures +$0.10."],
        ),
        model(
            "tripo/h3.5/image-to-3d",
            name="Tripo H3.5",
            workflow="Image to 3D",
            family="tripo-h3.5",
            output="3d",
            capabilities=["image-to-3d"],
            properties={"image_url": url("Photo or render of one object."), **_tripo35_fields()},
            required=["image_url"],
            docs_url="https://fal.ai/models/tripo3d/h3.5/image-to-3d",
            summary="Tripo's newest model: one image to a 3D model (GLB) up to 8K textures, through fal.ai.",
            notes=[NOTE, "$0.30 untextured, $0.40 / $0.50 / $0.60 textured; detailed geometry +$0.15."],
        ),
        model(
            "tripo/h3.5/text-to-3d",
            name="Tripo H3.5",
            workflow="Text to 3D",
            family="tripo-h3.5",
            output="3d",
            capabilities=["text-to-3d"],
            properties={
                "prompt": prompt(1024, "The object to model."),
                "negative_prompt": {"type": "string", "maxLength": 255, "description": "What to avoid."},
                **_tripo35_fields(),
            },
            required=["prompt"],
            docs_url="https://fal.ai/models/tripo3d/h3.5/text-to-3d",
            summary="Tripo's newest model: a description to a 3D model (GLB) up to 8K textures, through fal.ai.",
            notes=[NOTE, "$0.30 untextured, $0.40 / $0.50 / $0.60 textured; detailed geometry +$0.15."],
        ),
        model(
            "meshy/v7.1/image-to-3d",
            name="Meshy 7.1",
            workflow="Image to 3D",
            family="meshy-7.1",
            output="3d",
            capabilities=["image-to-3d"],
            properties={
                "image_url": url("JPG or PNG of one object."),
                "should_texture": _boolean(True, "Paint the model ($1.20 instead of $0.80)."),
                **_meshy_fields(),
            },
            required=["image_url"],
            docs_url="https://fal.ai/models/meshy/v7.1/image-to-3d",
            summary="Turns one image into a 3D model (GLB) with Meshy 7.1 through fal.ai.",
            notes=[NOTE, "$1.20 textured, $0.80 untextured.", "Also returns a preview image."],
        ),
    ]


MODELS = _models()


def _priced(endpoint: str, compute):
    """Precio documentado, si el precio unitario actual de fal sigue siendo una de las cifras de la página."""

    def price(i: dict, hints: dict, prices: dict) -> float | None:
        unit = prices.get(endpoint)
        if unit is None or not any(abs(unit - known) < 0.0005 for known in DOCUMENTED[endpoint]):
            return None
        return round(compute(i), 4)

    return price


def _trellis(i: dict) -> float:
    return {512: 0.25, 1024: 0.30, 1536: 0.35}[int(i.get("resolution", 1024))]


def _hunyuan_image(i: dict) -> float:
    textured = i.get("generate_type", "Normal") != "Geometry"
    extras = (textured and bool(i.get("enable_pbr"))) + any(i.get(v) for v in VIEWS) + ("face_count" in i)
    return (0.50 if textured else 0.30) + 0.20 * extras


def _hunyuan_text(i: dict) -> float:
    base = {"Normal": 0.50, "LowPoly": 0.60, "Geometry": 0.30}[i.get("generate_type", "Normal")]
    return base + 0.20 * (bool(i.get("enable_pbr")) + ("face_count" in i))


def _tripo(i: dict) -> float:
    textured = bool(i.get("texture", True)) or bool(i.get("pbr", True))
    base = (0.40 if i.get("texture_quality") == "detailed" else 0.30) if textured else 0.20
    return base + 0.20 * (i.get("geometry_quality") == "detailed") + 0.05 * bool(i.get("quad"))


def _tripo_text(i: dict) -> float:
    return _tripo(i) - 0.10


def _meshy_text(i: dict) -> float:
    return 0.80 if i.get("mode") == "preview" else 1.20


def _hunyuan36_image(i: dict) -> float:
    if i.get("generate_type", "Normal") == "Geometry":
        return 0.50
    return (1.70 if any(i.get(v) for v in VIEWS) else 1.30) + 0.10 * (i.get("texture_resolution") == "8k")


def _hunyuan36_text(i: dict) -> float:
    if i.get("generate_type", "Normal") == "Geometry":
        return 0.60
    return 1.40 + 0.10 * (i.get("texture_resolution") == "8k")


def _tripo35(i: dict) -> float:
    textured = bool(i.get("texture", True)) or bool(i.get("pbr", True))
    quality = {"detailed": 0.50, "extreme": 0.60}.get(i.get("texture_quality", "standard"), 0.40)
    return (quality if textured else 0.30) + 0.15 * (i.get("geometry_quality") == "detailed")


def _meshy_image(i: dict) -> float:
    return 1.20 if i.get("should_texture", True) else 0.80


def _meshy75(i: dict) -> float:
    textured = i.get("should_texture", True) and i.get("mode", "full") == "full"
    base = (1.40 if i.get("texture_resolution") == "8k" else 1.20) if textured else 0.80
    return base + 0.20 * (i.get("geometry_resolution", "standard") != "standard")


def _remesh(i: dict, out: dict) -> dict:
    """Meshy 7.5 solo respeta la topología y el número de polígonos con `should_remesh`."""
    return {**out, "should_remesh": True} if i.get("topology") == "quad" or "target_polycount" in i else out


def _meshy_t3(i: dict) -> float:
    return (1.00 if i.get("texture_resolution") == "8k" else 0.80) if i.get("should_texture", True) else 0.40


def _meshy_t3_faces(source: dict, hints: dict) -> None:
    if source.get("topology", "quad") == "quad" and source.get("target_polycount", 0) > 15000:
        raise unsupported(P, "Meshy T3 makes up to 15,000 quads; use triangle for more faces")


def _seed3d(i: dict) -> float:
    texture = SEED3D_TEXTURE[i.get("texture_resolution", "4k")] if i.get("texture", True) else 0
    return SEED3D_GEOMETRY[i.get("geometry_quality", "medium")] + texture


def _tripo35_views(i: dict, out: dict) -> dict:
    """La lista va en orden fijo (frente, izquierda, atrás, derecha): una vista saltada correría las demás."""
    if i.get("right_image_url") and not i.get("back_image_url"):
        raise unsupported(P, "Tripo H3.5 needs the back view to use the right view")
    order = ("image_url", "left_image_url", "back_image_url", "right_image_url")
    return {
        **{k: v for k, v in out.items() if k not in order},
        "image_urls": [i[k] for k in order if i.get(k)],
    }


def _views(i: dict, out: dict) -> dict:
    """Hunyuan3D 3.6 recibe las vistas extra como lista de `{view, image_url}`."""
    views = [{"view": v.split("_")[0], "image_url": i[v]} for v in VIEWS if i.get(v)]
    return {**out, "view_images": views} if views else out


def _tripo35_faces(source: dict, hints: dict) -> None:
    """Tripo H3.5 admite hasta 2M de caras con geometría estándar; 5M solo con la detallada."""
    if source.get("face_limit", 0) > 2_000_000 and source.get("geometry_quality") != "detailed":
        raise unsupported(P, "Tripo H3.5 takes more than 2,000,000 faces only with geometry_quality detailed")


def _no_style(value: str) -> str | None:
    return value or None


HUNYUAN36_KEEP = ("generate_type", "face_count", "enable_pbr", "texture_resolution", "seamless_texture")
TRIPO35_KEEP = ("texture", "pbr", "texture_quality", "geometry_quality", "face_limit")
MESHY_KEEP = ("topology", "target_polycount", "symmetry_mode", "enable_pbr", "pose_mode", "texture_prompt")
MESHY_T3_KEEP = ("should_texture", "topology", "target_polycount", "texture_resolution", "enable_pbr", "pose_mode",
                 "texture_prompt")  # fmt: skip
MESHY75_KEEP = (*MESHY_KEEP, "texture_resolution", "geometry_resolution")


def fal() -> dict[str, Route]:
    return {
        "microsoft/trellis-2/image-to-3d": Route(
            P, TRELLIS,
            Spec(P, TRELLIS, keep=("image_url", "resolution", "texture_size", "decimation_target", "remesh", "seed")),
            _priced(TRELLIS, _trellis),
        ),
        "tencent/hunyuan3d-3.1/image-to-3d": Route(
            P, HUNYUAN_IMAGE,
            Spec(P, HUNYUAN_IMAGE, rename={"image_url": "input_image_url"},
                 keep=(*VIEWS, "generate_type", "enable_pbr", "face_count")),
            _priced(HUNYUAN_IMAGE, _hunyuan_image),
        ),
        "tencent/hunyuan3d-3/text-to-3d": Route(
            P, HUNYUAN_TEXT,
            Spec(P, HUNYUAN_TEXT, keep=("prompt", "generate_type", "polygon_type", "enable_pbr", "face_count")),
            _priced(HUNYUAN_TEXT, _hunyuan_text),
        ),
        "tripo/h3.1/image-to-3d": Route(
            P, TRIPO,
            Spec(P, TRIPO, rename={"seed": "model_seed"},
                 keep=("image_url", "texture", "pbr", "texture_quality", "geometry_quality", "face_limit", "quad")),
            _priced(TRIPO, _tripo),
        ),
        "tripo/h3.1/text-to-3d": Route(
            P, TRIPO_TEXT,
            Spec(P, TRIPO_TEXT, rename={"seed": "model_seed"},
                 keep=("prompt", "negative_prompt", "texture", "pbr", "texture_quality", "geometry_quality",
                       "face_limit", "quad")),
            _priced(TRIPO_TEXT, _tripo_text),
        ),
        "meshy/v7.1/text-to-3d": Route(
            P, MESHY_TEXT,
            Spec(P, MESHY_TEXT, keep=("prompt", "mode", "seed", *MESHY_KEEP)),
            _priced(MESHY_TEXT, _meshy_text),
        ),
        "meshy/v7.1/image-to-3d": Route(
            P, MESHY_IMAGE,
            Spec(P, MESHY_IMAGE, keep=("image_url", "should_texture", *MESHY_KEEP)),
            _priced(MESHY_IMAGE, _meshy_image),
        ),
        "tencent/hunyuan3d-3.6/image-to-3d": Route(
            P, HUNYUAN36_IMAGE,
            Spec(P, HUNYUAN36_IMAGE, convert=dict.fromkeys(VIEWS, lambda v: None), build=_views,
                 keep=("image_url", *VIEWS, *HUNYUAN36_KEEP)),
            _priced(HUNYUAN36_IMAGE, _hunyuan36_image),
        ),
        "tencent/hunyuan3d-3.6/text-to-3d": Route(
            P, HUNYUAN36_TEXT,
            Spec(P, HUNYUAN36_TEXT, convert={"style": _no_style}, keep=("prompt", "style", *HUNYUAN36_KEEP)),
            _priced(HUNYUAN36_TEXT, _hunyuan36_text),
        ),
        "tripo/h3.5/image-to-3d": Route(
            P, TRIPO35_IMAGE,
            Spec(P, TRIPO35_IMAGE, rename={"seed": "model_seed"}, keep=("image_url", *TRIPO35_KEEP)),
            _priced(TRIPO35_IMAGE, _tripo35),
            check=_tripo35_faces,
        ),
        "tripo/h3.5/text-to-3d": Route(
            P, TRIPO35_TEXT,
            Spec(P, TRIPO35_TEXT, rename={"seed": "model_seed"},
                 keep=("prompt", "negative_prompt", *TRIPO35_KEEP)),
            _priced(TRIPO35_TEXT, _tripo35),
            check=_tripo35_faces,
        ),
        "tripo/h3.5/multiview-to-3d": Route(
            P, TRIPO35_VIEWS,
            Spec(P, TRIPO35_VIEWS, rename={"seed": "model_seed"}, build=_tripo35_views,
                 keep=("image_url", *VIEWS, *TRIPO35_KEEP)),
            _priced(TRIPO35_VIEWS, _tripo35),
            check=_tripo35_faces,
        ),
        "meshy/v7.5/image-to-3d": Route(
            P, MESHY75_IMAGE,
            Spec(P, MESHY75_IMAGE, keep=("image_url", "should_texture", *MESHY75_KEEP), build=_remesh),
            _priced(MESHY75_IMAGE, _meshy75),
        ),
        "meshy/v7.5/multi-image-to-3d": Route(
            P, MESHY75_MULTI,
            Spec(P, MESHY75_MULTI, keep=("image_urls", "should_texture", *MESHY75_KEEP), build=_remesh),
            _priced(MESHY75_MULTI, _meshy75),
        ),
        "meshy/v7.5/text-to-3d": Route(
            P, MESHY75_TEXT,
            Spec(P, MESHY75_TEXT, keep=("prompt", "mode", *MESHY75_KEEP), build=_remesh),
            _priced(MESHY75_TEXT, _meshy75),
        ),
        "meshy/t3-preview/image-to-3d": Route(
            P, MESHY_T3_IMAGE,
            Spec(P, MESHY_T3_IMAGE, keep=("image_url", *MESHY_T3_KEEP)),
            _priced(MESHY_T3_IMAGE, _meshy_t3), check=_meshy_t3_faces,
        ),
        "meshy/t3-preview/text-to-3d": Route(
            P, MESHY_T3_TEXT,
            Spec(P, MESHY_T3_TEXT, keep=("prompt", *MESHY_T3_KEEP)),
            _priced(MESHY_T3_TEXT, _meshy_t3), check=_meshy_t3_faces,
        ),
        "bytedance/seed3d-3/image-to-3d": Route(
            P, SEED3D,
            Spec(P, SEED3D, keep=("image_url", *(f"{side}_image_url" for side in SEED3D_SIDES), "geometry_quality",
                                  "texture", "texture_resolution")),
            _priced(SEED3D, _seed3d),
        ),
    }  # fmt: skip
