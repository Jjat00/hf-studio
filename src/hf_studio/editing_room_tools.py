"""Herramientas del Editing Room: de «qué quiere el usuario» a (modelo, entrada) para editar un tramo.

Seis herramientas, como el Editing Room de Higgsfield: luz, ángulo, mover cámara, lugar, persona y pincel. Cada una
elige su modelo por defecto (lo que ganó en las pruebas del 2026-12-01 y 02, ver la nota del vault) y escribe el
prompt con la receta del workflow de edición fiel de Higgsfield: qué se conserva (KEEP), la toma si se describe
(SOURCE) y solo el cambio pedido (CHANGE), en términos físicos. Los presets (`editing_room_presets.json`) vienen del
catálogo de Higgsfield: solo nombres y parámetros. El nombre de un preset nunca entra en el prompt: «Moonlight»
hizo que Seedance pintara una luna en la pared.

Las ediciones se crean después con el mismo flujo que una edición a mano (`/v1/editing-room/.../edits`).
"""

from __future__ import annotations

import json
import math
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SEEDANCE_FLASH = "bytedance/seedance-2.5-flash/video-edit"
SEEDANCE = "bytedance/seedance-2.5/video-edit"
KLING_FLASH = "kling-video/v4.0-flash/video-edit"
KLING = "kling-video/v4.0/video-edit"
GENJUTSU = "higgsfield/genjutsu/object-swap/v1.0"

ToolName = Literal["relight", "angle", "camera_move", "location", "swap_person", "brush"]

# Modelo por defecto primero. Luz: Kling (fiel, no dibuja). Cámara y ángulo: Seedance (Kling ignora los cambios
# de cámara). Persona: Seedance con la foto de referencia (Genjutsu, lo que usa Higgsfield, cuesta el doble).
MODELS: dict[str, list[str]] = {
    "relight": [KLING_FLASH, SEEDANCE_FLASH, SEEDANCE, KLING],
    "angle": [SEEDANCE_FLASH, SEEDANCE],
    "camera_move": [SEEDANCE_FLASH, SEEDANCE],
    "location": [SEEDANCE_FLASH, SEEDANCE, KLING_FLASH, KLING],
    "swap_person": [SEEDANCE_FLASH, SEEDANCE, GENJUTSU],
    "brush": [SEEDANCE_FLASH, SEEDANCE, KLING_FLASH, KLING],
}
# Ángulo y cámara re-renderizan el tono de toda la imagen: al exportar se iguala al original.
MATCH_COLOR = {"angle", "camera_move"}
MIN_SECONDS = {KLING_FLASH: 3.0, KLING: 3.0, SEEDANCE_FLASH: 4.0, SEEDANCE: 4.0, GENJUTSU: 4.0}

KEEP = (
    "KEEP: the same people, faces and identities, their performance, expressions, lip movements and timing, their "
    "clothes, the place and everything the change does not name; photorealistic, crisp native detail, no blur or "
    "softness; no captions, subtitles or on-screen text."
)
SAME_TONE = "Same colour and tone as the source."


class EditingToolError(ValueError):
    pass


@cache
def presets() -> dict:
    return json.loads(Path(__file__).with_name("editing_room_presets.json").read_text("utf-8"))


def preset(kind: str, preset_id: str) -> dict:
    found = next((p for p in presets()[kind] if p["id"] == preset_id), None)
    if found is None:
        raise EditingToolError(f"Unknown {kind} preset {preset_id!r}")
    return found


class Light(BaseModel):
    color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    az: float = Field(
        ge=-360, le=360, description="0 = de frente, 90 = desde la derecha del cuadro, 180 = detrás"
    )
    el: float = Field(ge=-90, le=90, description="0 = a la altura de los ojos, 90 = desde arriba")
    brightness: float = Field(100, ge=0, le=100)
    diffuse: float = Field(30, ge=0, le=100, description="0 = luz dura, 100 = muy suave")


class ToolParams(BaseModel):
    """Lo que pide el usuario para una herramienta. Cada herramienta usa sus campos."""

    preset: str | None = Field(None, max_length=40, description="Id de un preset de luz, ángulo o movimiento")
    lights: list[Light] | None = Field(None, max_length=4, description="Luz a medida")
    azimuth: float | None = Field(None, ge=0, lt=360, description="Ángulo: 0 de frente, 90 a la derecha")
    elevation: float | None = Field(None, ge=-30, le=90)
    shot: Literal["auto", "ws", "ms", "cu"] = "auto"
    prompt: str | None = Field(None, max_length=2000, description="Lo pedido con palabras")
    reference_image_url: str | None = Field(
        None, max_length=2083, description="Persona o lugar de referencia"
    )
    description: str | None = Field(None, max_length=2000, description="Qué muestra la toma y qué se dice")

    @field_validator("prompt", "description")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        """Un texto sin contenido (solo espacios o puntos) cuenta como no enviado."""
        if value is None:
            return None
        clean = value.strip()
        return clean if clean.strip(". ") else None


class ToolRequest(BaseModel):
    tool: ToolName
    params: ToolParams = Field(default_factory=ToolParams)
    model: str | None = Field(None, description="Otro de los modelos de la herramienta (MODELS)")
    resolution: str | None = Field(
        None, max_length=8, description="480p, 720p o 1080p si el modelo la ofrece"
    )

    @model_validator(mode="after")
    def _needs(self) -> ToolRequest:
        p = self.params
        if self.tool == "relight" and not (p.preset or p.lights or p.prompt):
            raise ValueError("relight needs a preset, lights or a prompt")
        if self.tool == "angle" and not (p.preset or p.azimuth is not None or p.prompt):
            raise ValueError("angle needs a preset, an azimuth or a prompt")
        if self.tool == "camera_move" and not (p.preset or p.prompt):
            raise ValueError("camera_move needs a preset or a prompt")
        if self.tool == "location" and not (p.prompt or p.reference_image_url):
            raise ValueError("location needs a prompt or a reference image")
        if self.tool == "swap_person" and not p.reference_image_url:
            raise ValueError("swap_person needs a reference image of the new person")
        if self.tool == "brush" and not p.prompt:
            raise ValueError("brush needs a prompt")
        return self


# --- Texto físico a partir de parámetros -----------------------------------------------------------------


def side(az: float) -> str:
    """De dónde viene algo según su azimut (0 de frente, positivo hacia la derecha del cuadro)."""
    a = (az + 180) % 360 - 180
    mag = abs(a)
    hand = "frame-right" if a > 0 else "frame-left"
    if mag < 20:
        return "from the front, near the camera"
    if mag < 65:
        return f"from the front {hand} side"
    if mag < 115:
        return f"from the {hand} side"
    if mag < 160:
        return f"from behind, on the {hand} side"
    return "from directly behind"


def height(el: float) -> str:
    if el >= 70:
        return "from straight above"
    if el >= 20:
        return "from above"
    if el <= -35:
        return "from well below"
    if el <= -10:
        return "from below"
    return "at eye level"


def colour_words(hex_color: str) -> str:
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    hi, lo = max(r, g, b), min(r, g, b)
    if hi - lo < 25:
        return "neutral white"
    if hi - lo < 50 and lo > 180:
        return "cool white" if b > r else "warm white"
    if r >= g + 150 and r >= b + 150:
        return "deep red"
    if g >= r + 60 and b >= r + 60 and abs(g - b) < 70:
        return "cyan"
    if r >= b + 60 and g >= b:
        return "warm amber" if g > r * 0.55 else "warm red-orange"
    if b >= r + 40 and b >= g:
        return "cool blue"
    if g >= r and g >= b:
        return "cyan" if b > r else "green"
    if r >= g + 60 and b >= g + 40:
        return "magenta"
    return "tinted"


def light_text(light: Light) -> str:
    hardness = (
        "hard, crisp" if light.diffuse < 25 else "soft" if light.diffuse < 70 else "very soft, wrapping"
    )
    strength = "strong" if light.brightness >= 80 else "medium" if light.brightness >= 45 else "faint"
    return (
        f"a {strength} {hardness} {colour_words(light.color)} light ({light.color}) coming {side(light.az)} and "
        f"{height(light.el)}"
    )


SHOTS = {"ws": "a wide shot", "ms": "a medium shot", "cu": "a close-up", "auto": "the same shot size"}


def angle_text(azimuth: float, elevation: float, shot: str) -> str:
    a = (azimuth + 180) % 360 - 180
    turn = "the same direction as the original camera"
    if abs(a) >= 5:
        hand = "frame-right" if a > 0 else "frame-left"
        turn = f"{abs(a):.0f} degrees around the person toward {hand}"
    if elevation >= 5:
        tilt = f"raised {elevation:.0f} degrees above the eye line, looking down"
    elif elevation <= -5:
        tilt = f"lowered {abs(elevation):.0f} degrees below the eye line, looking up"
    else:
        tilt = "at eye level"
    return (
        "CHANGE: only the camera angle, as if a second camera filmed the same moment: the camera is moved "
        f"{turn} and {tilt}, framing {SHOTS[shot]}, static camera. The place is seen consistently from the new "
        f"position. {SAME_TONE}"
    )


# --- Entrada del modelo ------------------------------------------------------------------------------------


def change_text(req: ToolRequest) -> str:
    p = req.params
    if req.tool == "relight":
        if p.lights or p.preset:
            lights = p.lights or [Light(**x) for x in preset("relight", p.preset)["lights"]]
            described = "; ".join(light_text(x) for x in lights)
            extra = f" {p.prompt.strip()}" if p.prompt else ""
            return (
                "CHANGE: relight only. Replace the current lighting with "
                + described
                + ". The light falls on "
                "the people and the room consistently, with natural shadows. Nothing is added to the scene; "
                f"framing, camera and everything else stay exactly the same.{extra}"
            )
        return f"CHANGE: relight only: {p.prompt.strip()} Nothing is added to the scene; framing and camera stay the same."
    if req.tool == "angle":
        if p.preset:
            found = preset("angles", p.preset)
            return angle_text(found["azimuth"], found["elevation"], p.shot)
        if p.azimuth is not None:
            return angle_text(p.azimuth, p.elevation or 0, p.shot)
        return f"CHANGE: only the camera angle: {p.prompt.strip()} {SAME_TONE}"
    if req.tool == "camera_move":
        what = preset("camera_moves", p.preset)["description"] if p.preset else p.prompt.strip()
        what = what.rstrip(".")
        return (
            f"CHANGE: only the camera motion. Instead of the original framing, {what[0].lower() + what[1:]}, "
            f"smoothly over the whole clip, keeping the person in frame. {SAME_TONE}"
        )
    if req.tool == "location":
        place = p.prompt.strip() if p.prompt else "the place shown in @image1"
        ref = " Use @image1 as the look of the new place." if p.reference_image_url and p.prompt else ""
        return (
            f"CHANGE: only the location. The people are now in {place}.{ref} Keep the people, their clothes, "
            "their performance, the camera, the framing and the light direction on their faces exactly as in "
            "the source."
        )
    if req.tool == "swap_person":
        extra = f" {p.prompt.strip()}" if p.prompt else ""
        return (
            "CHANGE: replace only the person: the person in the video becomes the person in @image1, with their "
            "face, hair and skin tone. They perform the exact same movements, gestures, head motion and lip "
            "movements in perfect timing and sit or stand in the same place. The place, camera, framing and "
            f"lighting stay exactly the same.{extra}"
        )
    return f"CHANGE: only this: {p.prompt.strip()} Everything else stays exactly the same."


def model_for(req: ToolRequest) -> str:
    allowed = MODELS[req.tool]
    model = req.model or allowed[0]
    if model not in allowed:
        raise EditingToolError(f"{req.tool} runs on {', '.join(allowed)}")
    return model


def build(req: ToolRequest, seconds: float, aspect: str) -> tuple[str, dict]:
    """(modelo, entrada sin video_url) para editar un tramo de `seconds` con esta herramienta."""
    model = model_for(req)
    if seconds < MIN_SECONDS[model] - 1e-6:
        raise EditingToolError(f"{model} edits ranges of at least {MIN_SECONDS[model]:.0f} s")
    p = req.params
    kling = model in (KLING_FLASH, KLING)
    video_ref, image_ref = ("@video_1", "@image_1") if kling else ("@video1", "@image1")
    source = f"SOURCE: {p.description.strip()}\n" if p.description else ""
    change = change_text(req).replace("@image1", image_ref)
    prompt = f"Edit {video_ref}.\n{source}{KEEP}\n{change}"
    images = [p.reference_image_url] if p.reference_image_url else []
    if model == GENJUTSU:
        data = {"prompt": prompt, "image_urls": images, "resolution": req.resolution or "720p"}
    elif kling:
        data = {"prompt": prompt, "duration": max(3, min(20, math.ceil(seconds - 0.05))),
                "aspect_ratio": aspect if aspect in ("21:9", "16:9", "9:16", "1:1") else "adaptive",
                "resolution": req.resolution or "720p"}  # fmt: skip
        if model == KLING_FLASH:
            data["resolution"] = "720p"
        if images:
            data["image_urls"] = images
    else:
        data = {"prompt": prompt, "resolution": req.resolution or "480p", "generate_audio": False}
        if images:
            data["image_urls"] = images
    return model, data


def aspect_of(width: int, height: int) -> str:
    """El formato de la lista de Kling más cercano al del video."""
    if not width or not height:
        return "16:9"
    r = width / height
    options = {"21:9": 21 / 9, "16:9": 16 / 9, "1:1": 1.0, "9:16": 9 / 16}
    name, value = min(options.items(), key=lambda kv: abs(math.log(r / kv[1])))
    return name if abs(math.log(r / value)) < 0.12 else "adaptive"


def public() -> dict:
    """Lo que ve la UI y el MCP: herramientas, sus modelos y los presets."""
    data = presets()
    return {
        "tools": [
            {
                "id": t,
                "models": MODELS[t],
                "default_model": MODELS[t][0],
                "match_color": t in MATCH_COLOR,
                "min_seconds": MIN_SECONDS[MODELS[t][0]],
            }
            for t in MODELS
        ],
        "angles": data["angles"],
        "camera_moves": data["camera_moves"],
        "relight": data["relight"],
    }
