"""Estimación de costo antes de generar, normalizada para la UI y los agentes.

Higgsfield responde `/estimate` de dos formas: un costo exacto (`credits`, `usd`, `discount`) o, en los
modelos medidos por uso, solo la fórmula en texto (`pricing_description`). Aquí:

- se rellenan con URLs de ejemplo los medios obligatorios que aún no se subieron, para poder
  cotizar antes de subir nada (el precio no depende del contenido de una imagen);
- se interpretan las fórmulas conocidas (a 2026-09) para dar un aproximado en USD, con la
  base del cálculo y lo que falte para afinarlo (p. ej. la duración del video de entrada).
"""

from __future__ import annotations

import math
import re
from typing import Any

PLACEHOLDER = {
    "image": "https://example.com/hf-studio-placeholder.png",
    "video": "https://example.com/hf-studio-placeholder.mp4",
    "audio": "https://example.com/hf-studio-placeholder.wav",
}
PLACEHOLDER_PRESET = "c2143317-f28d-4c3c-a0b8-39bd547e08a7"  # el de ejemplo de la documentación de Restyle
SHORT_SIDE = {"480p": 480, "720p": 720, "1080p": 1080, "2k": 1440, "4k": 2160}
MONEY = r"\$(\d+(?:\.\d+)?)"  # sin el punto final de la frase
RESTYLE = "higgsfield/genjutsu/restyle/v1.0"
RESTYLE_MAX_SECONDS = 30  # Restyle recorta el video de origen a sus primeros 30 s (y cobra solo esos)
GENJUTSU_LIGHT_MAX_SECONDS = 15  # Genjutsu Light usa solo los primeros 15 s del video de origen
MINIMAX_MAX_PREPARED_SECONDS = (
    14.8  # MiniMax H3 Lite/Highspeed preparan los videos de referencia a 14,8 s en total
)


def _media_kind(key: str) -> str | None:
    if not (key.endswith(("_url", "_urls")) or key == "input_images"):
        return None
    if key.startswith("video"):
        return "video"
    if key.startswith("audio"):
        return "audio"
    return "image"


def _condition_holds(condition: dict, args: dict) -> bool:
    """Evalúa la condición de un `if` con `required` (y `minItems` de sus listas: MiniMax H3 Lite), `not` y
    `anyOf` (HappyWan: «si no hay image_url, end_image_url»; «si no hay imágenes ni videos, audios»). Una
    condición vacía no se cumple, como antes."""
    if not condition:
        return False
    holds = True
    if "required" in condition:
        cond = set(condition["required"])
        filled = all(
            len(args[key]) >= condition.get("properties", {}).get(key, {}).get("minItems", 0)
            for key in cond & args.keys()
            if isinstance(args[key], list)
        )
        holds = bool(cond) and cond <= args.keys() and filled
    if "not" in condition:
        holds = holds and not _condition_holds(condition["not"], args)
    if "anyOf" in condition:
        holds = holds and any(_condition_holds(c, args) for c in condition["anyOf"])
    return holds


def _branch_required(schema: dict, args: dict) -> set[str]:
    """Campos que exigen las ramas if/then/else que aplican a `args`, también anidadas (Seedance 2.5:
    si no hay imágenes, videos; si no hay videos, audios)."""
    if "if" not in schema:
        return set()
    branch = schema.get("then" if _condition_holds(schema["if"], args) else "else", {})
    return set(branch.get("required", [])) | _branch_required(branch, args)


def fill_placeholders(schema: dict, args: dict) -> tuple[dict, list[str]]:
    """Devuelve (entrada con medios de ejemplo, campos rellenados). Respeta if/then/else."""
    props = schema.get("properties", {})
    required = set(schema.get("required", [])) | _branch_required(schema, args)
    filled = dict(args)
    added = []
    missing = {
        k for k in required if k not in args or args[k] == []
    }  # una lista vacía obligatoria también falta
    for key in sorted(missing):
        kind = _media_kind(key)
        if kind:
            url = PLACEHOLDER[kind]
            filled[key] = [url] if props.get(key, {}).get("type") == "array" or key == "input_images" else url
            added.append(key)
        elif key in ("prompt", "multi_prompt") and props.get(key, {}).get("type") == "string":
            filled[key] = "cost preview"
            added.append(key)
        elif key == "preset_id" and props.get(key, {}).get("format") == "uuid":
            # Genjutsu Restyle: el estilo no cambia el precio; se cotiza antes de elegirlo.
            filled[key] = PLACEHOLDER_PRESET
            added.append(key)
    return filled, added


def _output_size(args: dict) -> tuple[int, int, bool]:
    """(ancho, alto, supuesto): el formato puede venir de la imagen de entrada; si no, 16:9."""
    res = str(args.get("resolution") or args.get("quality") or "720p").lower()
    short = SHORT_SIDE.get(res, 720)
    ratio = str(args.get("aspect_ratio") or "")
    assumed = False
    try:
        a, b = (float(x) for x in ratio.split(":"))
    except ValueError:
        a, b, assumed = 16.0, 9.0, True
    long = round(short * max(a, b) / min(a, b))
    return (long, short, assumed) if a >= b else (short, long, assumed)


def _count_video_inputs(args: dict) -> int:
    n = 0
    for key, value in args.items():
        if key.startswith("video") and _media_kind(key):
            n += len(value) if isinstance(value, list) else 1
    return n


def _hdr_rate(text: str, res: str) -> float | None:
    """Recargo HDR por segundo de salida (Kling 4.0, 2026-11-24): «HDR adds $0.047 per second of output video at
    1080p or $0.078 at 4K»."""
    if m := re.search(r"HDR adds (.*?)(?:,|\.\s|\.$)", text):
        rates = {
            r.lower(): float(v)
            for v, r in re.findall(MONEY + r"(?: per second of output video)? at (\d+[pK])", m.group(1))
        }
        return rates.get(res)
    return None


# Kling O3 y Omni no tienen `resolution`: la da el modo.
MODE_RESOLUTION = {"std": "720p", "pro": "1080p", "4k": "4k"}


def _tier(args: dict, res: str, rates: dict) -> str:
    """Resolución que se cobra. Sin campo `resolution`, la del modo o la única publicada (Motion Control Pro: 1080p)."""
    if args.get("resolution"):
        return res
    if (tier := MODE_RESOLUTION.get(str(args.get("mode") or "").lower())) and tier in rates:
        return tier
    return next(iter(rates)) if len(rates) == 1 else res


def _billed_seconds(
    text: str, args: dict, seconds: float, input_secs: float | None, output_follows_input: bool
) -> tuple[float | None, list[str]]:
    """Segundos que se cobran: los de salida, la suma de los planos o, si el texto lo dice, los del video de origen
    redondeados («Billed duration is the source video duration rounded up to a whole second»)."""
    shots = args.get("multi_prompt")
    if args.get("multi_shots") and isinstance(shots, list) and "sum of the" in text:
        lengths = [shot.get("duration") for shot in shots if isinstance(shot, dict)]
        if lengths and all(isinstance(n, int | float) for n in lengths):
            return float(sum(lengths)), []
    source = re.search(
        r"Billed duration is the [\w-]+ video duration rounded (up to a|to the nearest) whole second"
        r"(?:, capped at (\d+) seconds)?",
        text,
    )
    rounds_up = "video and rounded up to a whole second" in text  # Seedance 2.5 video-edit
    if not source and not (rounds_up and output_follows_input):
        return seconds, []
    if input_secs is None:
        return None, ["input video duration"]
    if source and source.group(1) == "to the nearest":
        billed = max(1, math.floor(float(input_secs) + 0.5))
    else:
        billed = math.ceil(float(input_secs))
    if source and source.group(2):
        billed = min(billed, int(source.group(2)))
    return float(billed), []


def _sound_rates(text: str, res: str) -> tuple[tuple[float, float], str] | None:
    """((sin sonido, con sonido), resolución) de los modelos que cobran distinto según el audio."""
    if m := re.search(
        r"USD per second of output video at (\d+[pK]): audio off \(sound=off\): "
        + MONEY
        + r"; audio on \(sound=on\): "
        + MONEY,
        text,
    ):
        return (float(m.group(2)), float(m.group(3))), m.group(1).lower()
    if "| Resolution | Audio off | Audio on |" in text and (
        m := re.search(rf"\| {re.escape(res)} \| {MONEY} \| {MONEY} \|", text)
    ):
        return (float(m.group(1)), float(m.group(2))), res
    return None


def approximate(
    description: str, args: dict, hints: dict, model_id: str | None = None, output_follows_input: bool = False
) -> dict:
    """Interpreta la fórmula de precio. Devuelve usd (o None), base del cálculo y datos que faltan.
    `output_follows_input`: el modelo no tiene `duration` y su salida dura lo que el video de entrada
    (Seedance 2.5 video-edit); sin esto se cotizarían 5 s de salida."""
    seconds = float(args.get("duration") or 5)
    res = str(args.get("resolution") or "720p").lower()
    input_secs = hints.get("input_video_seconds")
    has_video_input = _count_video_inputs(args) > 0
    if output_follows_input and has_video_input and input_secs is not None:
        seconds = float(input_secs)
    missing: list[str] = []
    text = description

    # A0) Tarifa única por segundo pedido (MAGI-2, 2026-11-24): «USD 0.08/sec. 1 concurrent generation per account…».
    if m := re.search(r"USD (\d+(?:\.\d+)?)/sec\b", text):
        return {"usd": seconds * float(m.group(1)), "basis": f"{seconds:g}s × ${m.group(1)}/s", "missing": []}

    # A0b) Seedance 2.6 y 2.6 Flash (2026-12-26): «Base rates per second in USD. 720p $0.2647, 1080p $0.6518, 4K
    # $1.1052. The selected rate applies to each second of generated video.» Con referencias, dos listas («Without a
    # video reference, … With a video reference, …»). Solo se cobra la salida: al editar, «The source duration is rounded
    # up to whole seconds»; al extender, «Only the added seconds are billed».
    # A0c) PixVerse V7 (2026-12-26): «Rates per second of output video are $0.078125 at 480p, … and $0.53125 at 2K».
    base = re.search(r"Base rates per second in USD\. (.*?\d)\. (?:The |Only )", text)
    output = re.search(r"Rates per second of output video are (.*?\d[pK])\. ", text)
    if base or output:
        if output:
            rates = {r.lower(): float(v) for v, r in re.findall(MONEY + r" at (\d+[pK])", output.group(1))}
        else:
            listed = base.group(1)
            if split := re.search(r"Without a video reference, (.*?)\. With a video reference, (.*)", listed):
                listed = split.group(2 if has_video_input else 1)
            rates = {r.lower(): float(v) for r, v in re.findall(r"(\d+[pK]) " + MONEY, listed)}
        if res not in rates:
            return {"usd": None, "basis": f"no published rate for {res}", "missing": []}
        if output_follows_input:
            if input_secs is None:
                return {"usd": None, "basis": f"${rates[res]:g}/s of input video at {res}",
                        "missing": ["input video duration"]}  # fmt: skip
            seconds = float(math.ceil(float(input_secs)))
        return {
            "usd": seconds * rates[res],
            "basis": f"{seconds:g}s × ${rates[res]:g}/s at {res}",
            "missing": [],
        }

    # A) Por segundo generado según resolución.
    if m := re.search(r"per generated second by resolution: (.*?)\. ", text):
        rates = dict(re.findall(r"(\d+p) " + MONEY, m.group(1)))
        if res in rates:
            return {
                "usd": seconds * float(rates[res]),
                "basis": f"{seconds:g}s × ${rates[res]}/s at {res}",
                "missing": [],
            }

    # A2) Por segundo total (salida + videos de referencia), según resolución (Wan 3.0 reference-to-video).
    if m := re.search(r"Priced per total video second: (.*?)\. Total billable", text):
        rates = dict(re.findall(r"(\d+p) " + MONEY + r"/s", m.group(1)))
        if res in rates:
            billable, basis = seconds, f"{seconds:g}s"
            if has_video_input:
                if input_secs is None:
                    missing.append("input video duration")
                else:
                    billable += float(input_secs)
                    basis = f"({seconds:g}s + {float(input_secs):g}s of input video)"
            return {"usd": billable * float(rates[res]), "basis": f"{basis} × ${rates[res]}/s at {res}",
                    "missing": missing}  # fmt: skip

    # A3) Kling 4.0 (reference-to-video y video-edit, a 2026-10): «Without input video: 720p $0.157/s, 1080p $0.235/s,
    # charged on output duration. With input video: 720p $0.094/s, …, charged on output duration + max(total input
    # video duration, output duration)».
    if m := re.search(
        r"Without input video: (.*?), charged on output duration\. With input video: (.*?), charged", text
    ):
        rates = dict(re.findall(r"(\d+p) " + MONEY + r"/s", m.group(2 if has_video_input else 1)))
        if res in rates:
            billable, basis = seconds, f"{seconds:g}s"
            if has_video_input:
                if input_secs is None:
                    missing.append("input video duration")
                    billable = 2 * seconds
                    basis = f"({seconds:g}s + {seconds:g}s assumed for the input video)"
                else:
                    # El recorte a 30 s es por video y aquí solo se conoce la suma: se usa entera (por lo alto).
                    billable = seconds + max(float(input_secs), seconds)
                    basis = f"({seconds:g}s + max({float(input_secs):g}s of input video, {seconds:g}s))"
            return {"usd": billable * float(rates[res]), "basis": f"{basis} × ${rates[res]}/s at {res}",
                    "missing": missing}  # fmt: skip

    # A3b) Kling 4.0 desde 2026-11: «- Without video input: 720p: $0.1257; 1080p: $0.1879. - With video input: 720p:
    # $0.1544; …. Total price = selected rate × output duration in seconds. Input video duration is not added». La
    # tarifa depende de si hay video de entrada, pero solo se cobra la salida.
    # A3d) Seedance 2.5 y Kling 4.0 desde 2026-11-24: «Standard self-serve rates in USD per video second: 480p:
    # $0.1177; 720p: $0.2647; 1080p: $0.6518. Total price = selected rate × output duration» (Kling 4.0 suma «4K:
    # $0.549»). Seedance 2.5 reference-to-video lo da en dos listas, sin y con video de entrada (como A3b).
    per_rate = re.search(r"Without video input: (.*?)\.\s*- With video input: (.*?)\.\s", text)
    # A3e) Kling 4.5 Preview (2026-12-14): «Rates in USD per video second: 480p draft: $0.049; 1080p: $0.197».
    plain_rate = re.search(r"[Rr]ates in USD per video second: (.*?)\.\s", text)
    if per_rate or plain_rate:
        listed = per_rate.group(2 if has_video_input else 1) if per_rate else plain_rate.group(1)
        rates = {r.lower(): v for r, v in re.findall(r"(\d+[pK])(?: draft)?: " + MONEY, listed)}
        tier = _tier(args, res, rates)
        if tier in rates:
            billed, missing = _billed_seconds(text, args, seconds, input_secs, output_follows_input)
            if billed is None:
                return {
                    "usd": None,
                    "basis": f"${rates[tier]}/s of input video at {tier}",
                    "missing": missing,
                }
            usd, basis = billed * float(rates[tier]), f"{billed:g}s × ${rates[tier]}/s at {tier}"
            if str(args.get("dynamic_range") or "").lower() == "hdr":
                hdr = _hdr_rate(text, tier)
                if hdr is None:
                    return {"usd": None, "basis": f"no published HDR rate for {tier}", "missing": []}
                usd, basis = usd + billed * hdr, f"{basis} + HDR {billed:g}s × ${hdr:g}/s"
            return {"usd": usd, "basis": basis, "missing": []}

    # A3f) Con y sin sonido (2026-12-18). Kling 2.6 y 3.0: «USD per second of output video at 1080p: audio off
    # (sound=off): $0.0666; audio on (sound=on): $0.1332». PixVerse V6: una tabla «| 720p | $0.045 | $0.060 |».
    if sound := _sound_rates(text, res):
        (off, on), tier = sound
        with_sound = args.get("sound", "on") == "on" and args.get("generate_audio", True) is not False
        rate, label = (on, "with audio") if with_sound else (off, "no audio")
        billed, _ = _billed_seconds(text, args, seconds, input_secs, output_follows_input)
        return {
            "usd": billed * rate,
            "basis": f"{billed:g}s × ${rate:g}/s at {tier} ({label})",
            "missing": [],
        }

    # A3g) Kling 4.0 video-edit (2026-12-18): 720p y 1080p por segundo de salida; «4K: $0.329 × (output duration +
    # max(total input video duration, output duration))». El recargo HDR va solo sobre la salida.
    if edit := re.search(
        r"are charged per second of output video: (.*?)\. .*?4K: " + MONEY + r" × \(output duration \+ max\(",
        text,
        re.DOTALL,
    ):
        rates = {r.lower(): float(v) for r, v in re.findall(r"(\d+p): " + MONEY, edit.group(1))}
        if res == "4k":
            if input_secs is None:
                return {"usd": None, "basis": f"${edit.group(2)}/s of output + input video at 4k",
                        "missing": ["input video duration"]}  # fmt: skip
            billable = seconds + max(float(input_secs), seconds)
            usd, basis = billable * float(edit.group(2)), f"{billable:g}s × ${edit.group(2)}/s at 4k"
        elif res in rates:
            usd, basis = seconds * rates[res], f"{seconds:g}s × ${rates[res]:g}/s at {res}"
        else:
            return {"usd": None, "basis": f"no published rate for {res}", "missing": []}
        if str(args.get("dynamic_range") or "").lower() == "hdr":
            hdr = _hdr_rate(text, res)
            if hdr is None:
                return {"usd": None, "basis": f"no published HDR rate for {res}", "missing": []}
            usd, basis = usd + seconds * hdr, f"{basis} + HDR {seconds:g}s × ${hdr:g}/s"
        return {"usd": usd, "basis": basis, "missing": []}

    # A3c) Kling 4.0 Flash (2026-11): «720p: without input video, $0.094 per output second. With input video, $0.063
    # per billable second. Billable duration = output duration + max(total input video duration, output duration)».
    # La edición publica solo la segunda parte («720p: $0.063 per billable second. Billable duration = …»).
    flash = re.search(
        r"(\d+p): without input video, "
        + MONEY
        + r" per output second\. With input video, "
        + MONEY
        + r" per billable second",
        text,
    ) or re.search(
        r"(\d+p): " + MONEY + r" per billable second\. Billable duration = output duration \+ max", text
    )
    if flash:
        groups = flash.groups()
        tier, plain, with_video = groups[0], (groups[1] if len(groups) == 3 else None), groups[-1]
        if res != tier:
            return {"usd": None, "basis": f"no published rate for {res}", "missing": []}
        if not has_video_input and plain is not None:
            return {
                "usd": seconds * float(plain),
                "basis": f"{seconds:g}s × ${plain}/s at {res}",
                "missing": [],
            }
        if input_secs is None:
            billable, basis = 2 * seconds, f"({seconds:g}s + {seconds:g}s assumed for the input video)"
            missing.append("input video duration")
        else:
            # El recorte a 20 s es por clip y aquí solo se conoce la suma: se usa entera (por lo alto).
            billable = seconds + max(float(input_secs), seconds)
            basis = f"({seconds:g}s + max({float(input_secs):g}s of input video, {seconds:g}s))"
        return {"usd": billable * float(with_video), "basis": f"{basis} × ${with_video}/s at {res}",
                "missing": missing}  # fmt: skip

    # A4) Genjutsu Light (a 2026-10): «Priced per total second by resolution: 480p $0.05, …. Billable seconds = output
    # duration + the sum of input reference video durations … trims the source to 15 seconds; output duration is
    # rounded up». La salida dura lo que el video de origen recortado a 15 s; la entrada se cuenta entera (por lo alto:
    # la doc no dice si se cobra antes o después del recorte).
    if m := re.search(r"Priced per total second by resolution: (.*?)\. ", text):
        rates = dict(re.findall(r"(\d+p) " + MONEY, m.group(1)))
        if res not in rates:
            return {"usd": None, "basis": f"no published rate for {res}", "missing": []}
        rate = float(rates[res])
        if input_secs is None:
            return {"usd": None, "basis": f"${rate}/s of output + input video at {res}",
                    "missing": ["input video duration"]}  # fmt: skip
        out_secs = math.ceil(min(float(input_secs), GENJUTSU_LIGHT_MAX_SECONDS))
        billable = out_secs + float(input_secs)
        return {"usd": billable * rate, "basis": f"({out_secs}s output + {float(input_secs):g}s of input video) × ${rate}/s at {res}",
                "missing": []}  # fmt: skip

    # A4b) Genjutsu Light desde 2026-12-18: «Price per second (output): 480p — $0.0739; 720p — $0.1471; …». Ya solo
    # cobra la salida, que dura lo que el video de origen recortado a 15 s.
    if m := re.search(r"Price per second \(output\): (.*)", text):
        rates = {r.lower(): float(v) for r, v in re.findall(r"(\d+[pK]) — " + MONEY, m.group(1))}
        if res not in rates:
            return {"usd": None, "basis": f"no published rate for {res}", "missing": []}
        if input_secs is None:
            return {"usd": None, "basis": f"${rates[res]:g}/s of output at {res}",
                    "missing": ["input video duration"]}  # fmt: skip
        out_secs = math.ceil(min(float(input_secs), GENJUTSU_LIGHT_MAX_SECONDS))
        return {"usd": out_secs * rates[res], "basis": f"{out_secs}s output × ${rates[res]:g}/s at {res}",
                "missing": []}  # fmt: skip

    # A5) HappyWan (2026-12-08): «USD per second by resolution: 480p $0.05; 720p $0.10; 1080p $0.20. Price = (total
    # measured input video seconds + output seconds) × rate» y en Prime dos tarifas, «(480p / 720p / 1080p): input
    # video $0.0408 / $0.084 / $0.168; output video $0.068 / $0.14 / $0.28». En video-edit la salida dura lo que el
    # video de origen: su esquema no tiene `duration` (`output_follows_input`). Prime a 4K (2026-12-18) va aparte:
    # «4K costs $0.279 per input video second plus $0.459 per SDR or $0.531 per HDR output second».
    single = re.search(r"USD per second by resolution: (.*?)\. Price = \(total measured input video", text)
    split = re.search(
        r"USD per second by resolution \(([^)]*)\): input video ([^;]*); output video (.*?)\. Price", text
    )
    if single or split:
        if single:
            rates_in = rates_out = {
                r.lower(): float(v) for r, v in re.findall(r"(\d+p) " + MONEY, single.group(1))
            }
        else:
            tiers = [t.strip().lower() for t in split.group(1).split("/")]
            rates_in = dict(zip(tiers, (float(v) for v in re.findall(MONEY, split.group(2))), strict=False))
            rates_out = dict(zip(tiers, (float(v) for v in re.findall(MONEY, split.group(3))), strict=False))
            if uhd := re.search(
                f"4K costs {MONEY} per input video second plus {MONEY} per SDR or {MONEY} per HDR output second",
                text,
            ):
                hdr = str(args.get("dynamic_range") or "").lower() == "hdr"
                rates_in["4k"], rates_out["4k"] = float(uhd.group(1)), float(uhd.group(3 if hdr else 2))
        if res not in rates_out or res not in rates_in:
            return {"usd": None, "basis": f"no published rate for {res}", "missing": []}
        if has_video_input and input_secs is None:
            return {"usd": None, "basis": f"${rates_out[res]:g}/s of output + ${rates_in[res]:g}/s of input video "
                    f"at {res}", "missing": ["input video duration"]}  # fmt: skip
        in_secs = float(input_secs) if has_video_input else 0.0
        out_secs = in_secs if output_follows_input else seconds
        usd = in_secs * rates_in[res] + out_secs * rates_out[res]
        if not in_secs:
            basis = f"{out_secs:g}s × ${rates_out[res]:g}/s at {res}"
        elif single:
            basis = f"({out_secs:g}s + {in_secs:g}s of input video) × ${rates_out[res]:g}/s at {res}"
        else:
            basis = f"{out_secs:g}s × ${rates_out[res]:g}/s + {in_secs:g}s of input video × ${rates_in[res]:g}/s at {res}"
        return {"usd": usd, "basis": basis, "missing": []}

    # B) Tokens de video: segundos × ancho × alto × 24 / 1024.
    if "video tokens" in text.lower():
        billable = seconds
        if ("input video seconds" in text or "input video duration" in text) and has_video_input:
            if input_secs is None:
                missing.append("input video duration")
            else:
                billable += float(input_secs)
        width, height, assumed = _output_size(args)
        tokens = math.ceil(billable * width * height * 24 / 1024)
        big = res == "4k"
        # Tarifas por 1.000 tokens, de la más específica a la más general.
        patterns = [
            # Seedance 2.5 (a 2026-10): «Each 1,000 video tokens costs $A at 480p or 720p and $B at 1080p», y en
            # reference-to-video además «If video inputs are provided, … $C per 1,000 tokens at 480p or 720p and
            # $D at 1080p».
            (
                has_video_input and res != "4k",
                r"If video inputs are provided.*?"
                + MONEY
                + r" per 1,000 tokens at 480p or 720p and "
                + MONEY
                + r" at 1080p",
                2 if res == "1080p" else 1,
            ),
            (
                res != "4k",
                r"[Ee]ach 1,000 video tokens costs? "
                + MONEY
                + r" at 480p or 720p and "
                + MONEY
                + r" at 1080p",
                2 if res == "1080p" else 1,
            ),
            (
                has_video_input,
                r"with video input — 480p/720p/1080p " + MONEY + r", 4K " + MONEY,
                1 if not big else 2,
            ),
            (True, r"480p/720p/1080p " + MONEY + r", 4K " + MONEY, 1 if not big else 2),
            (
                True,
                r"cost " + MONEY + r" without video input or " + MONEY + r" with video input",
                2 if has_video_input else 1,
            ),
            (True, r"each 1,000 video tokens cost " + MONEY, 1),
        ]
        rate = None
        for applies, pattern, group in patterns:
            if applies and (m := re.search(pattern, text)):
                rate = float(m.group(group))
                break
        if rate is not None:
            basis = f"{billable:g}s × {width}×{height} → {tokens:,} tokens × ${rate}/1K"
            if assumed:
                basis += " (16:9 assumed)"
            return {"usd": tokens / 1000 * rate, "basis": basis, "missing": missing}

    # C) Por segundo de video de entrada (Genjutsu): «costs $0.318 at 480p, $0.681 at 720p, $1.632 at 1080p».
    # C2) Restyle: «Roughly costs $0.318 per second at 480p, …»; se cobra por segundo del video de origen,
    # recortado a 30 s y redondeado hacia arriba.
    per_input = re.search(r"Each second of input video costs (.*?)(?:\.\s|\.$)", text)
    per_source = (
        re.search(r"costs (" + MONEY + r" per second at \d+p.*)", text)
        if has_video_input and model_id == RESTYLE
        else None
    )
    if found := per_input or per_source:
        rates = {
            r: float(usd) for usd, r in re.findall(MONEY + r"(?: per second)? at (\d+p)", found.group(1))
        }
        if res not in rates:
            return {"usd": None, "basis": f"no published rate for {res}", "missing": []}
        rate = rates[res]
        if input_secs is None:
            return {
                "usd": None,
                "basis": f"${rate}/s of input video at {res}",
                "missing": ["input video duration"],
            }
        secs = float(input_secs) if per_input else min(float(input_secs), RESTYLE_MAX_SECONDS)
        secs = math.ceil(secs)
        return {"usd": secs * rate, "basis": f"{secs}s of input video × ${rate}/s", "missing": []}

    # D) Salida 2K por segundo + imágenes de referencia extra.
    if m := re.search(
        r"costs "
        + MONEY
        + r" per generated second\. The first (\w+) reference images are included; each additional reference image costs "
        + MONEY,
        text,
    ):
        refs = len(args.get("image_urls") or [])
        included = {"five": 5}.get(m.group(2), 5)
        extra = max(0, refs - included)
        usd = seconds * float(m.group(1)) + extra * float(m.group(3))
        return {
            "usd": usd,
            "basis": f"{seconds:g}s × ${m.group(1)}/s + {extra} extra refs × ${m.group(3)}",
            "missing": [],
        }

    # D2) MiniMax H3 Lite y Highspeed reference-to-video (a 2026-11): «480P: $0.025 per second of output video and
    # prepared input video. 768P: $0.04 per second of output video and prepared input video. The first 5 reference
    # images are included; each additional image costs $0.02». Los videos se preparan a 14,8 s en total como mucho
    # (pueden recortarse o alargarse): se cotiza la duración medida con ese tope.
    if m := re.search(
        r"The first (\d+) reference images are included; each additional image costs " + MONEY, text
    ):
        rates = {
            r.lower(): float(v)
            for r, v in re.findall(r"(\d+P): " + MONEY + r" per second of output video", text)
        }
        if res in rates:
            extra = max(0, len(args.get("image_urls") or []) - int(m.group(1)))
            billable, basis = seconds, f"{seconds:g}s"
            if has_video_input:
                if input_secs is None:
                    missing.append("input video duration")
                else:
                    prepared = min(float(input_secs), MINIMAX_MAX_PREPARED_SECONDS)
                    billable += prepared
                    basis = f"({seconds:g}s + {prepared:g}s of input video)"
            return {
                "usd": billable * rates[res] + extra * float(m.group(2)),
                "basis": f"{basis} × ${rates[res]:g}/s at {res} + {extra} extra refs × ${m.group(2)}",
                "missing": missing,
            }

    # E) Imagen por tokens (Marketing Studio 2.5): tarifa publicada por millón de tokens. El uso real se conoce
    # al terminar, pero la imagen de salida domina y depende de la calidad y la resolución: se cotiza por lo alto.
    if (out := re.search(r"image output " + MONEY, text)) and (
        estimate := _image_tokens_estimate(text, args, out)
    ):
        return estimate

    # F) Por tokens de texto/imagen (uso real): no se puede anticipar con precisión.
    return {"usd": None, "basis": "usage-based pricing (final cost depends on actual tokens)", "missing": []}


# Tokens de una imagen de salida «1k» por calidad: la tabla publicada de los modelos de imagen por tokens en su
# formato base (1024×1024), que es lo que cobra Higgsfield también en 9:16. Cada salto de resolución cuadruplica los
# píxeles. Calidades sin tabla (xhigh, max) no se cotizan: quedan sin precio y piden aprobación.
# Calibrado con el cobro real del 2026-10-07: 22 imágenes Flare/Sunburst 1k media con 43 referencias costaron
# ~$0,85 y esta fórmula da ~$0,90 (un 6 % por lo alto). Con la tabla de 1024×1536 y 1.600 tokens por referencia
# daba el doble.
IMAGE_OUTPUT_TOKENS = {"low": 272, "medium": 1056, "high": 4160}
RESOLUTION_AREA = {"1k": 1, "2k": 4, "4k": 16}
# Una imagen de referencia de entrada (se normaliza antes de enviarse).
IMAGE_INPUT_TOKENS = 600


def _image_tokens_estimate(text: str, args: dict, out: re.Match) -> dict | None:
    quality = str(args.get("quality") or ("high" if "defaults to high" in text.lower() else "")).lower()
    resolution = str(args.get("resolution") or "2k").lower()
    if quality not in IMAGE_OUTPUT_TOKENS or resolution not in RESOLUTION_AREA:
        return None
    out_tokens = IMAGE_OUTPUT_TOKENS[quality] * RESOLUTION_AREA[resolution]
    refs = len(args.get("image_urls") or [])
    in_rate = float(m.group(1)) if (m := re.search(r"image input " + MONEY, text)) else 0.0
    text_rate = float(m.group(1)) if (m := re.search(r"text input " + MONEY, text)) else 0.0
    prompt_tokens = len(str(args.get("prompt") or "")) // 3 + 1
    usd = (
        out_tokens * float(out.group(1)) + refs * IMAGE_INPUT_TOKENS * in_rate + prompt_tokens * text_rate
    ) / 1e6
    basis = f"≈{out_tokens:,} image tokens ({quality}, {resolution}) × ${out.group(1)}/1M"
    if refs:
        basis += f" + {refs} refs × ${in_rate:g}/1M"
    # Ads Studio: cada concepto del lote es una imagen (2k y calidad alta fijas) y se cobra la suma. Higgsfield
    # publica ≈$0.084 por imagen como ejemplo, sin ser un tope: se cotiza por lo alto, igual que Marketing Studio.
    if (n := int(args.get("batch_size") or 1)) > 1:
        usd, basis = usd * n, f"{n} images × ({basis})"
    return {"usd": usd, "basis": basis + " (upper estimate; billed by actual tokens)", "missing": []}


def normalize(
    raw: dict[str, Any],
    args: dict,
    hints: dict,
    placeholders: list[str],
    model_id: str | None = None,
    output_follows_input: bool = False,
) -> dict:
    if raw.get("type") == "estimate" or "credits" in raw:
        discount = raw.get("discount") or {}
        return {
            "kind": "exact",
            "credits": float(raw["credits"]),
            "usd": float(raw["usd"]),
            "discount_pct": float(discount["percentage"]) if discount.get("percentage") else None,
            "basis": "Higgsfield estimate" + (" (media not uploaded yet)" if placeholders else ""),
            "missing": [],
            "description": None,
        }
    desc = raw.get("pricing_description", "")
    approx = approximate(desc, args, hints, model_id, output_follows_input)
    return {
        "kind": "approx" if approx["usd"] is not None else "formula",
        "credits": None,
        "usd": round(approx["usd"], 4) if approx["usd"] is not None else None,
        "discount_pct": None,
        "basis": approx["basis"] + " · before discounts",
        "missing": approx["missing"],
        "description": desc,
    }


async def quote(
    hf, catalog, model: dict, args: dict, hints: dict, target: tuple[str, dict] | None = None
) -> dict:
    """Cotiza una entrada (con medios de ejemplo si faltan). Lanza HiggsfieldError solo si es de credenciales.
    `target`: (id, entrada) en Higgsfield de un modelo de `store/` que allí tiene otra forma."""
    from .higgsfield import HiggsfieldError

    filled, placeholders = fill_placeholders(model["input_schema"], args)
    errors = catalog.validate(model["id"], filled)
    if errors:
        return {"kind": "unavailable", "credits": None, "usd": None, "discount_pct": None,
                "basis": "Invalid input: " + "; ".join(f"{e['path']}: {e['message']}" for e in errors[:3]),
                "missing": [], "description": None, "errors": errors}  # fmt: skip
    try:
        raw = await hf.estimate(*(target or (model["id"], filled)))
    except HiggsfieldError as exc:
        if exc.kind == "auth":
            raise
        reason = (
            "Higgsfield needs the real media to price this model; upload it first"
            if placeholders
            else f"Higgsfield could not price this request ({exc.message})"
        )
        return {"kind": "unavailable", "credits": None, "usd": None, "discount_pct": None,
                "basis": reason, "missing": placeholders, "description": None}  # fmt: skip
    props = model["input_schema"].get("properties", {})
    follows = model.get("output") == "video" and "duration" not in props
    # Las fórmulas de video se aplican a lo que el modelo hará: si faltan duración o resolución, sus valores por
    # defecto (Kling 4.0 dura 10 s y sale en 1080p si no se dice otra cosa; Kling O3 va en modo pro).
    defaults = (
        ("duration", "resolution", "mode", "sound", "generate_audio")
        if model.get("output") == "video"
        else ()
    )
    priced = {k: props[k]["default"] for k in defaults if k not in filled and "default" in props.get(k, {})}
    return normalize(raw, {**priced, **filled}, hints, placeholders, model["id"], follows)


def total(quotes: list[dict], counts: list[int]) -> dict:
    """Suma de USD y créditos; `complete` es False si algún ítem no tiene precio."""
    usd = credits = reserve = 0.0
    complete = True
    for q, n in zip(quotes, counts, strict=True):
        if q.get("usd") is None or q.get("missing"):
            complete = False
            continue
        usd += q["usd"] * n
        credits += (q.get("credits") or 0) * n
        reserve += (q.get("reserve_usd") or 0) * n
    return {"usd": round(usd, 4), "credits": round(credits, 3) or None, "complete": complete,
            "reserve_usd": round(reserve, 4) or None}  # fmt: skip
