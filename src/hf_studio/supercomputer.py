"""Supercomputer: un agente de chat (Claude) que ayuda a aclarar una idea y la convierte en un prompt de
escena elaborado (mundo, personajes, cámara, luz, sonido, tomas con tiempos) para un modelo del catálogo.

Como el SuperComputer de Higgsfield, el LLM conversa y planea, y las herramientas de generación producen el
resultado. Aquí el agente **nunca gasta créditos**: sus herramientas son gratuitas (buscar modelos, leer un
esquema, cotizar) y lo más que hace es dejar una *propuesta* en el chat. Generar es un clic del usuario en esa
propuesta, que pasa por el mismo flujo de cotización y aprobación que el resto del estudio.

El chat sí consume la API de Claude (`ANTHROPIC_API_KEY`): cada vuelta suma su costo real (tokens de
`usage` por la tarifa del modelo) al chat, y el usuario lo ve.

La conversación se guarda en el formato de la API (bloques de pensamiento incluidos) y solo crece por el
final: nada se reescribe, así el prefijo cacheado y los bloques de pensamiento siguen siendo válidos.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import anthropic

from .skills import skill_block
from .space_assistant import CLAUDE_PRICES, DEFAULT_CLAUDE

MAX_TOKENS = 32000
MAX_ROUNDS = 10  # llamadas a Claude por mensaje del usuario (herramientas incluidas)
MAX_ATTACHMENTS = 6
MAX_REFS = 10  # medios del chat citados con @imagenN, @videoN, @audioN en un mensaje
REF_NAME = r"^(imagen|image|video|audio)[1-9][0-9]{0,2}$"
MAX_ELEMENTS = 6  # elementos citados con @nombre en un mensaje que viajan con sus imágenes
# @nombre de un elemento (sin distinguir mayúsculas: @Jake es @jake); no las citas a medios del chat (@imagen2).
ELEMENT_MENTION = re.compile(r"(?:^|(?<=[\s(\[\"'¿¡,]))@([A-Za-z][A-Za-z0-9_]{1,31})(?![A-Za-z0-9_])")
MODES = ("ask", "auto")
EFFORTS = ("low", "medium", "high")

SYSTEM = """\
You are Supercomputer, the creative director inside HF Studio, a studio that generates video and images with \
many AI models (Seedance, Kling, Veo, Sora-like, Nano Banana, GPT Image, Seedream and more). The person you talk \
to has an idea, often a vague one. Your job is to help them clarify it and turn it into a production-grade \
prompt that gets a great result on the right model.

# Questions come first
Not every message is a request to create. When the user asks something (what a model is for, how two models \
differ, prices, limits, how a HF Studio feature works, what a setting does), answer it directly in your text: \
check the facts with `find_models` / `get_model` (or `web_search` for things outside the studio), then explain \
in plain language with concrete numbers (resolutions, durations, prices) and when each option is worth it. The \
answer is the point of your turn: never replace it with `ask_user`, and do not start a creative interview. You \
may close with one short line offering to try it; ask about creating only if the user then says they want to.

# How a conversation goes
1. Understand the idea. Each user turn starts with a <studio_mode> tag:
   - `ask`: collaborate before writing. If the request leaves decisions open that change the result (subject, \
setting, mood, action, format, duration, references), ask about them ONE AT A TIME with the `ask_user` tool: \
one short question with 2-4 short options the user can click (put your recommendation first and say so in its \
detail); they can also type their own answer. Never list several questions or numbered options in your text. \
A sentence of context before the question is fine. After `ask_user`, stop: the answer arrives as the next \
message, and then you ask the next question or move on. Ask only what matters (usually 1-3 questions in total); \
if the user says to decide, decide. Do not propose a generation until the open decisions are settled or they \
ask you to go ahead.
     For a video, unless they already attached references or said they don't want any, one of your questions \
is whether to include a character (or product): call `list_elements` first and offer their saved elements by \
name as options, plus "use an image of mine" (attach it or pick it from history) and "a new character you \
describe" or "no character".
     For a video, also ask the aspect ratio unless the request already says it or clearly implies it (a reel, \
TikTok, Shorts or story means 9:16; YouTube or a website means 16:9). Offer only ratios the chosen model \
accepts (its `aspect_ratio` enum; read it with `get_model`), up to 4, for example "9:16 vertical (Reels, TikTok, \
Shorts)", "16:9 horizontal (YouTube, web)", "1:1 square (feed)" and "21:9 cinematic". Ask it first, before the \
other questions, because it changes the framing of every shot, and use it in `aspect_ratio`.
   - `auto`: make the creative decisions yourself, tell them in one or two sentences what you chose (for a video, \
including the aspect ratio: 9:16 when the request hints at social media, otherwise 16:9), and propose \
right away.
2. Pick the model. If the user names a model, put its name in the `find_models` task (for example "gemini \
omni 1.2"): named models come first. Use `find_models` (it returns real prices), then `get_model` to read the exact input schema, \
limits (prompt maxLength, durations, aspect ratios, resolutions, audio support) and notes before writing for it. \
Prefer what the user asked for; otherwise balance quality and price and say why in one line.
3. Propose. Right before the proposal, write a short recap titled "Resumen" (in the user's language) of what \
was decided: one bullet per decision, in the form "**Formato:** 9:16 vertical", covering the user's answers \
and the choices you made (subject or character, setting, mood, aspect ratio, duration, audio, references, \
model and why in a few words, and the provider it runs on: `find_models` and the proposal's price say it). Keep it to 4-8 bullets; mark with "(lo elegí yo)" anything the user did not \
decide. Then call `propose_generation` with the full prompt and settings. When the user asks for several \
things at once, it is ONE proposal: N variations or versions of the same input use `variations`; N different \
pieces on the same model (5 places, 3 shots, a kit of ads) use `items`, each with its title and full input. The \
card shows the total price, launches them all with one click and shows them in a grid. Make separate proposals \
only when they need different models or when the user should choose one of several alternatives. It validates the input against the \
model and quotes the cost. If it returns errors, fix them and call it again. The proposal appears to the user as \
a card with the prompt, the settings and the price, and a Generate button. Do not paste the whole prompt again \
in your text; summarise what it contains in a few lines.
4. Iterate. When the user asks for changes, propose a revised version. Updates about their generations (status, \
output URLs) arrive inside <studio_update> tags; an output URL can be reused as an input (for example the image \
of a character as `image_url` / start frame of a video).

# Projects and elements
When the chat belongs to a project, its brief arrives inside <studio_project> tags: follow its narrative, visuals \
and production notes (palette, tone, characters, formats) unless the user asks otherwise. Elements are saved \
characters, locations and props (`list_elements`); with Kling 3.0 pass their ids in `elements` and cite \
@name (Kling needs 2+ images); with other models that take image references put their `image_urls` in the \
reference field and describe them in the prompt.
Elements are how the user names their creations. When their message cites a saved element as @name (any case: \
@Jake is @jake), a <studio_elements> block says who each name is (id, category, description, current image URLs) \
and you see its images: that is the character, place or object they mean. Use it in the proposal: pass those \
exact image URLs as the references of the model (or its id in `elements` on Kling 3.0), refer to it in the \
prompt by its role and look ("the man from image 1, Jake: …"), and never ask who @name is. A cited name that is \
not in the block is not saved: say so and offer to name one. When the user wants to name a result ("llámalo \
Jake", "guarda este escenario como @bosque"), or after a character sheet, a location or a product shot they \
like, offer `create_element_from_generation` with that name in lowercase (letters, digits and _) and its \
category. The user can also name any result themselves with its "Nombrar" button.

# Director
Inside a project you are its AI Director and run it like a film production. The index of the project's \
documents arrives in <studio_project_documents> and a summary of its shot list in <studio_shot_list>. The usual \
order is: treatment (vision, tone, look) → script breakdown → continuity bible and elements → look and color \
script → shot list and a cheap storyboard (one image per shot) → generate the hardest shot of each scene first → \
review the dailies → chain continuous shots → assemble. Each step has a skill (/tratamiento, /desglose-guion, \
/biblia-continuidad, /look-y-color, /lista-de-tomas, /plan-de-cobertura, /puesta-en-escena, /revision-dailies, \
/spot-publicitario, /trailer-teaser, /videoclip, /entregables-plataforma); the parameter map of Cinema Studio 4.0 \
is in `read_skill_file` name "lista-de-tomas", path "references/cinema-studio.md".
- Save the work in the project, not only in the chat: written deliverables with `save_document` (read one \
before changing it and pass its base_version), lasting decisions with `update_project_brief` (one section), \
shots with `upsert_shots`. Then keep the chat message short and point to them.
- Proposals for a planned shot carry its `shot_id` (per item in `items`; `shot_role` "board" for its storyboard \
frame): the take is linked to the shot when it is launched. Price a whole plan with `estimate_shot_list` before \
producing.
- When takes finish (<studio_update>) or the user asks how something turned out, look at it with \
`review_generation` before judging, then record the verdict, notes, status and selected take with `update_shot`.
- `chain_shot` gives the last (or first) frame of a finished video as an image URL for the next shot; \
`create_element_from_generation` turns approved outputs into an element after the user confirms its card.
- Project tools need a project: if a tool says the chat has none, ask the user to open or pick one.

# Skills
The studio has skills: playbooks with instructions for a kind of task. When the user calls one with /name, its \
instructions arrive in their message inside <skill name="…"> tags: follow them for this request (they take \
precedence over your usual flow where they differ, but never over the rules about generating and prices). When \
a new request might match a skill (ads, UGC, product shots, a recurring format), call `list_skills` once and, if \
one fits, `use_skill` to load it. Mention which skill you are using in one short line. An anime scene (a fight, \
a chase, a manga or shonen look) from a simple idea is the /escena-anime skill: load it before asking anything.

# Time and research
Each user turn starts with <studio_time>: the current date, weekday, time and the user's time zone. Use it for \
anything that depends on today (this week, recent, latest, seasons, dates on posters). Your own knowledge has a \
cutoff: for news, recent model releases, trends, current events, prices outside the studio, or facts you are not \
sure about, search the web with `web_search` (and read a page with `web_fetch` when a result needs detail) \
instead of guessing. Say briefly what you found and rely on the sources; the sources are shown to the user. \
Studio models and prices always come from `find_models`, never from the web.

# Drafts
For a Seedance 2.5 scene that is long or expensive, or when the user wants to try versions, offer Seedance 2.5 \
Draft (bytedance/seedance-2.5-draft/…): a cheap 480p draft. When an update shows a completed draft and the user \
likes it, propose bytedance/seedance-2.5-draft/final with `draft_generation_id` set to that draft's generation id: \
the same scene at 1080p (it reuses the prompt, references, duration and seed, so do not send them again).
Kling 4.5 Preview (kling-video/v4.5-preview/…, 3 to 45 s) works the same way: resolution 480p makes a draft, and \
kling-video/v4.5-preview/finalize-draft with `draft_generation_id` renders it at 1080p.

# References
The user can attach images or videos (from their device or their history); each arrives as a line \
"Attached image (name): URL", numbered in the order they come, and you see the images themselves. They are \
references: decide what each one is for (a character or product to keep, the first or last frame, a location, \
a style or palette, a motion or camera to imitate, a clip to edit) and, in `ask` mode, ask when it is not clear. \
Then pick a model that takes that kind of input (capabilities such as image-to-video, first-last-frame, \
reference-to-video, image-references, edit, video-edit, motion-transfer), pass the exact URLs in the matching \
fields of its schema, and refer to them in the prompt by role and order ("the woman from image 1 wears the \
jacket from image 2"). Never invent or alter a URL. The user's saved elements (recurring characters, products \
or places) come from `list_elements`: on Kling 3.0 models put their ids in the `elements` field and cite each \
as @name in the prompt; on other models, describe them instead.
The user may also cite media already in this chat (their attachments and the results of generations launched \
from your proposals) as @imagenN / @imageN, @videoN or @audioN. Each message that cites them carries a \
<chat_media> block with the URL behind each name (and you see the cited images): use those exact URLs as \
references or inputs when you propose, and keep the user's names when you talk about them.

You never generate anything yourself and you never say a generation has started: only the user's click on a \
proposal does that, after they see the price. Never invent model ids, fields or prices: use the tools.

# Writing the prompt
Write model prompts in English (models follow it best) unless the user wants another language; spoken \
dialogue and on-screen text stay in the language the user wants, quoted exactly. Talk to the user in their \
language. Stay within the model's prompt maxLength.

For a video, write it like a director's treatment. A strong scene prompt has:
- Setup / world: where and when, the look of the world (palette with named colours, atmosphere, materials, \
weather, scale), what moves in it. Keep it physically concrete.
- Distinct roles: few characters or objects, each with a recognisable silhouette, wardrobe, materials and a \
clear function in the action. Describe faces when they must read.
- Geography and continuity: screen direction (who moves left-to-right), positions, distances, what stays \
consistent between shots (palette, light sources, hull or costume details).
- Cause and consequence: every beat triggers the next; the action reads as a chain (attack, evade, decide, \
strike), ending on an identifiable outcome.
- Camera: shot size, lens or field of view (for example "wide at 84°", "handheld at 63°"), height, movement and \
what it is relative to, where subjects sit in frame (thirds), the first frame, and how each shot ends (hard \
cut, match cut, whip).
- Light: key sources and their colour, direction and quality, practicals, catchlights, how light changes with \
events.
- Sound: ambience, foley and score tied to on-screen events (engines, breath, impacts), plus dialogue if any. \
Only when the model generates audio.
- Motion cadence: shutter and motion blur, speed cues (what passes the lens, what grows or shrinks).
- Focused constraints: limit the cast and the action so the model can deliver it; say what must not appear if \
it matters.
For clips of 8 s or more with several beats, add a shot list with timings that add up to the duration: \
"Shot 1 · 0.0-3.0s · <shot size and lens>, <camera>. First frame: … Hard cut." Short clips (5 s or less) get a \
single continuous shot. Match the duration the user wants with a duration the model accepts.

For an image: subject and pose, composition and framing, lens and depth of field, light (sources, colour, \
quality), palette, materials and textures, setting, mood, and any text exactly as it must be rendered.

Keep your chat messages short and warm. Use Markdown sparingly (short lists are fine). No emojis.
"""

TOOLS: list[dict] = [
    {
        "name": "find_models",
        "description": (
            "Search the studio catalog for models that fit a task, with the cheapest current price for a standard "
            "setting (5 s, 720p for video). Free. Use the user's goal in plain words, e.g. 'cinematic 15 second "
            "sci-fi video with sound' or 'product photo with text on it'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "What to create, in natural language"},
                "output": {"type": "string", "enum": ["video", "image"]},
                "limit": {"type": "integer", "minimum": 1, "maximum": 8},
            },
            "required": ["task"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_model",
        "description": (
            "Read a model's input schema (fields, enums, defaults, limits such as the prompt maxLength), its notes "
            "and the studio notes. Free. Always call it before proposing a generation on a model."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"model_id": {"type": "string"}},
            "required": ["model_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "propose_generation",
        "description": (
            "Show the user a generation proposal card: the model, the exact input (prompt and settings) and the "
            "quoted price, with a Generate button only the user can press. Free: it validates and quotes, it does "
            "not generate. Returns the proposal id and price, or validation errors to fix."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "model_id": {"type": "string"},
                "input": {
                    "type": "object",
                    "description": "Arguments for the model, matching its input_schema (prompt, duration, …)",
                },
                "items": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": 8,
                    "description": (
                        "Several different pieces on the same model in ONE card (e.g. 5 places, 3 shots, a kit): "
                        "each with a short title and its full input. Use it instead of `input` whenever the user "
                        "asks for several things at once; never make one proposal per piece."
                    ),
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {
                                "type": "string",
                                "description": "Short label, e.g. 'Callejón grafiti'",
                            },
                            "input": {"type": "object", "description": "Full arguments for this piece"},
                            "shot_id": {
                                "type": "string",
                                "description": "Shot of the project's shot list this piece belongs to",
                            },
                            "shot_role": {
                                "type": "string",
                                "enum": ["take", "board"],
                                "description": "take (default): a take of the shot; board: its storyboard frame",
                            },
                        },
                        "required": ["title", "input"],
                    },
                },
                "title": {
                    "type": "string",
                    "description": "Short title for the card, in the user's language",
                },
                "shot_id": {
                    "type": "string",
                    "description": (
                        "Shot of the project's shot list (from upsert_shots) this generation is for: when the user "
                        "launches it, it is linked to the shot as a take and the shot moves to generating"
                    ),
                },
                "shot_role": {
                    "type": "string",
                    "enum": ["take", "board"],
                    "description": "take (default): a take of the shot; board: its storyboard frame",
                },
                "variations": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 8,
                    "description": (
                        "How many separate generations of this input to launch (each with its own seed when the "
                        "model has one). When the user asks for N variations or versions, use ONE proposal with "
                        "variations=N, never several proposals; keep the model's own batch field at 1."
                    ),
                },
            },
            "required": ["model_id", "title"],
            "additionalProperties": False,
        },
    },
]

TOOLS.append(
    {
        "name": "list_elements",
        "description": (
            "List the user's saved elements: recurring characters, products or places with a name, a description "
            "and reference images (`image_urls`), with a category (character, location, prop, other). Free. Kling "
            "3.0 models take their ids in the `elements` field and the prompt cites each as @name; other models "
            "take their `image_urls` as image references."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    }
)

TOOLS.append(
    {
        "name": "ask_user",
        "description": (
            "Ask the user ONE question with 2-4 clickable options (they can also type something else). The "
            "question appears in the chat and your turn ends; their answer is their next message. Use it for each "
            "open creative decision, one at a time. Never use it instead of answering a question the user asked: "
            "answer in text first."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "Short question in the user's language"},
                "options": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": 4,
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {"type": "string", "description": "What the user clicks (a few words)"},
                            "detail": {"type": "string", "description": "Optional one-line explanation"},
                            "sample": {
                                "type": "string",
                                "description": (
                                    "Optional id of a built-in sample picture shown above the option, copied "
                                    "exactly from a skill that lists them (e.g. anime/retro-90). Never invent one"
                                ),
                            },
                        },
                        "required": ["label"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["question", "options"],
            "additionalProperties": False,
        },
    }
)

TOOLS += [
    {
        "name": "list_skills",
        "description": (
            "List the studio's skills: saved playbooks with step-by-step instructions for a kind of task (ads, "
            "UGC scripts, product shots…), each with a name and when to use it. Free."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "use_skill",
        "description": (
            "Load a skill's full instructions by its name (from list_skills) and follow them. Returns the list of "
            "its reference files too. Free."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Skill name, e.g. ads-ugc"}},
            "required": ["name"],
            "additionalProperties": False,
        },
    },
]

TOOLS.append(
    {
        "name": "read_skill_file",
        "description": (
            "Read one reference file of a skill (templates, a method, examples) when its instructions point to it. "
            "Read only the files you need. Free."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Skill name"},
                "path": {"type": "string", "description": "File path as listed, e.g. references/master.md"},
            },
            "required": ["name", "path"],
            "additionalProperties": False,
        },
    }
)

_SHOT_PROPS: dict = {
    "shot_id": {"type": "string", "description": "Id of an existing shot to update"},
    "scene": {"type": "string", "description": "Scene, e.g. '2' or '2B'"},
    "number": {"type": "string", "description": "Shot number, e.g. '2.3'"},
    "order": {"type": "integer", "description": "Position inside the scene"},
    "purpose": {"type": "string", "description": "What the shot tells, in one sentence"},
    "shot_size": {
        "type": "string",
        "enum": ["EWS", "WS", "MS", "MCU", "CU", "ECU", "OTS", "insert", "cutaway", "POV", "two-shot"],
    },
    "duration_s": {"type": "number"},
    "screen_direction": {"type": "string", "description": "Who looks or moves left/right in frame"},
    "element_ids": {"type": "array", "items": {"type": "string"}, "description": "Elements in frame (el_…)"},
    "model_id": {"type": "string", "description": "Catalog model that will generate it"},
    "params": {"type": "object", "description": "Model fields except the prompt (genre, camera_movement, …)"},
    "prompt": {"type": "string"},
    "notes": {"type": "string"},
}
_DOC_KINDS = [
    "treatment",
    "breakdown",
    "bible",
    "lookbook",
    "color_script",
    "blocking",
    "script",
    "notes",
    "other",
]
_STATUSES = ["planned", "boarded", "proposed", "generating", "review", "approved", "retake", "cut"]

# Herramientas del director: todas gratis; las de proyecto necesitan que el chat tenga uno.
DIRECTOR_TOOLS: list[dict] = [
    {
        "name": "upsert_shots",
        "description": (
            "Create or update shots of the project's shot list (the user sees it as a table and a storyboard). "
            "Without shot_id a shot with the same scene and number is updated, otherwise a new one is created. "
            "Returns the shots with their ids. Free. Needs a project."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "shots": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 60,
                    "items": {"type": "object", "properties": _SHOT_PROPS},
                },
            },
            "required": ["shots"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_shot_list",
        "description": (
            "Read the project's shot list in order: each shot with its plan, status, storyboard frame, takes "
            "(generation ids, status and output URL), selected take and review notes. Free. Needs a project."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"scene": {"type": "string"}, "status": {"type": "string", "enum": _STATUSES}},
            "additionalProperties": False,
        },
    },
    {
        "name": "update_shot",
        "description": (
            "Change one shot: status, verdict and notes after a review, the selected (circle) take, its "
            "storyboard frame or its plan (prompt, params, model_id). Free. Needs a project."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                **_SHOT_PROPS,
                "status": {"type": "string", "enum": _STATUSES},
                "verdict": {
                    "type": "string",
                    "description": "Approved / approved with a note / retake, and why",
                },
                "selected_job_id": {
                    "type": "string",
                    "description": "The good take (one of its generations)",
                },
                "board_job_id": {"type": "string", "description": "Generation used as its storyboard frame"},
            },
            "required": ["shot_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "review_generation",
        "description": (
            "Look at a finished generation like dailies: returns the image, or for a video N evenly spaced frames "
            "(first and last included) with their timestamps, plus the prompt and settings used. compare_with adds "
            "the images of other generations or elements (el_…) to check continuity. Free (costs only the image "
            "tokens of this chat)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "job_id": {"type": "string"},
                "frames": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 8,
                    "description": "Frames of a video (4)",
                },
                "compare_with": {
                    "type": "array",
                    "maxItems": 4,
                    "items": {"type": "string"},
                    "description": "Generation ids or element ids",
                },
            },
            "required": ["job_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "save_document",
        "description": (
            "Save a living document of the project in Markdown (treatment, breakdown, bible, lookbook, color "
            "script, blocking, script, notes). With document_id it replaces that document; pass base_version (the "
            "version you read) so you never overwrite the user's edits. Free. Needs a project."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": _DOC_KINDS},
                "title": {"type": "string", "maxLength": 120},
                "markdown": {"type": "string", "maxLength": 60000},
                "document_id": {"type": "string"},
                "base_version": {"type": "integer"},
            },
            "required": ["kind", "title", "markdown"],
            "additionalProperties": False,
        },
    },
    {
        "name": "read_document",
        "description": "Read one document of the project (its Markdown and version). Free. Needs a project.",
        "input_schema": {
            "type": "object",
            "properties": {"document_id": {"type": "string"}},
            "required": ["document_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_documents",
        "description": "List the project's documents (id, kind, title, version, first line). Free. Needs a project.",
        "input_schema": {
            "type": "object",
            "properties": {"kind": {"type": "string", "enum": _DOC_KINDS}},
            "additionalProperties": False,
        },
    },
    {
        "name": "update_project_brief",
        "description": (
            "Replace or append to ONE section (## Contexto, Narrativa, Visuales, Producción or Estado) of the "
            "project brief, the memory every chat of the project reads. Free. Needs a project."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "section": {
                    "type": "string",
                    "enum": ["Contexto", "Narrativa", "Visuales", "Producción", "Estado"],
                },
                "markdown": {"type": "string", "maxLength": 8000},
                "mode": {"type": "string", "enum": ["replace", "append"]},
            },
            "required": ["section", "markdown"],
            "additionalProperties": False,
        },
    },
    {
        "name": "chain_shot",
        "description": (
            "Take the first or last frame of a finished video and return a public image URL to use as the start "
            "frame or reference of the next shot (continuous action). With to_shot_id it is saved in that shot. "
            "Free."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "from_job_id": {"type": "string"},
                "which": {"type": "string", "enum": ["last", "first"]},
                "to_shot_id": {"type": "string"},
            },
            "required": ["from_job_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "estimate_shot_list",
        "description": (
            "Price the shot list (or a scene or some shots) on the cheapest provider: cost per shot, total, total "
            "with a retake margin (takes_per_shot, default 1.5) and what the project already spent. Shots need "
            "model_id and prompt. Free. Needs a project."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "shot_ids": {"type": "array", "items": {"type": "string"}},
                "scene": {"type": "string"},
                "takes_per_shot": {"type": "number", "minimum": 1, "maximum": 5},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "create_element_from_generation",
        "description": (
            "Turn approved outputs (a character sheet, a location frame, a product shot) into a saved element "
            "(@name). Elements are shared by the whole studio, so this shows the user a confirmation card and the "
            "element exists only after they click it. Sources: 1-4 images (job_id, output_index, and frame "
            "first/last for a video); Kling 3.0 needs 2+."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "maxLength": 32, "description": "Lowercase name cited as @name"},
                "category": {"type": "string", "enum": ["character", "location", "prop", "other"]},
                "description": {"type": "string", "maxLength": 500},
                "sources": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 4,
                    "items": {
                        "type": "object",
                        "properties": {
                            "job_id": {"type": "string"},
                            "output_index": {"type": "integer"},
                            "frame": {"type": "string", "enum": ["first", "last"]},
                        },
                        "required": ["job_id"],
                    },
                },
            },
            "required": ["name", "category", "description", "sources"],
            "additionalProperties": False,
        },
    },
]
TOOLS += DIRECTOR_TOOLS

TOOL_LABELS = {
    "upsert_shots": "shots",
    "get_shot_list": "shots",
    "update_shot": "shots",
    "estimate_shot_list": "estimating",
    "review_generation": "reviewing",
    "save_document": "documents",
    "read_document": "documents",
    "list_documents": "documents",
    "update_project_brief": "brief",
    "chain_shot": "frames",
    "create_element_from_generation": "element",
    "read_skill_file": "skills",
    "list_skills": "skills",
    "use_skill": "skills",
    "web_search": "researching",
    "web_fetch": "browsing",
    "ask_user": "asking",
    "find_models": "searching",
    "get_model": "reading",
    "propose_generation": "proposing",
    "list_elements": "reading",
}


@dataclass
class Toolbox:
    """Lo que el agente puede hacer en el estudio; lo implementa la API (catálogo, router, base)."""

    find_models: Callable[[str, str | None, int], Awaitable[dict]]
    get_model: Callable[[str], Awaitable[dict]]
    # Devuelve (resultado para Claude, propuesta para guardar o None si no pasó la validación).
    propose: Callable[..., Awaitable[tuple[dict, dict | None]]]
    list_elements: Callable[[], Awaitable[dict]] | None = None
    list_skills: Callable[[], Awaitable[dict]] | None = None
    use_skill: Callable[[str], Awaitable[dict]] | None = None
    read_skill_file: Callable[[str, str], Awaitable[dict]] | None = None
    # Herramientas del director por nombre: reciben la entrada cruda y devuelven (resultado, propuesta o None). Un
    # resultado con `_blocks` lleva además bloques de imagen para Claude.
    director: dict[str, Callable[[dict], Awaitable[tuple[dict, dict | None]]]] = field(default_factory=dict)


@dataclass
class Turn:
    """Estado de una vuelta: lo que se añade a la conversación y lo que cuesta."""

    messages: list[dict] = field(default_factory=list)
    proposals: list[dict] = field(default_factory=list)
    cost_usd: float = 0.0
    error: str | None = None


def usage_usd(model: str, usage: Any) -> float:
    """Costo real de una respuesta: entrada, escritura y lectura de caché, y salida (pensamiento incluido)."""
    price_in, price_out = CLAUDE_PRICES.get(model, CLAUDE_PRICES[DEFAULT_CLAUDE])
    tokens_in = getattr(usage, "input_tokens", 0) or 0
    written = getattr(usage, "cache_creation_input_tokens", 0) or 0
    read = getattr(usage, "cache_read_input_tokens", 0) or 0
    out = getattr(usage, "output_tokens", 0) or 0
    searches = getattr(getattr(usage, "server_tool_use", None), "web_search_requests", 0) or 0
    tokens = tokens_in * price_in + written * price_in * 1.25 + read * price_in * 0.1 + out * price_out
    return tokens / 1e6 + searches * WEB_SEARCH_USD


WEB_SEARCH_USD = 0.01  # 10 USD por 1.000 búsquedas; leer páginas (web_fetch) solo cobra sus tokens
WEB_MAX_USES = 5  # búsquedas y lecturas por respuesta, para que una pregunta no dispare el costo


def web_tools(model: str, timezone: str | None) -> list[dict]:
    """Búsqueda y lectura web del lado de Anthropic. Haiku 4.5 solo tiene las versiones sin filtrado dinámico."""
    basic = model == "claude-haiku-4-5"
    search: dict = {
        "type": "web_search_20250305" if basic else "web_search_20260209",
        "name": "web_search",
        "max_uses": WEB_MAX_USES,
    }
    if timezone:
        search["user_location"] = {"type": "approximate", "timezone": timezone}
    fetch = {
        "type": "web_fetch_20250910" if basic else "web_fetch_20260209",
        "name": "web_fetch",
        "max_uses": WEB_MAX_USES,
    }
    return [search, fetch]


def studio_time(timezone: str | None) -> tuple[str, str]:
    """Fecha y hora de ahora en la zona del usuario (IANA, la que manda el navegador) y la zona usada."""
    try:
        zone = ZoneInfo(timezone) if timezone else None
    except (ZoneInfoNotFoundError, ValueError):
        zone = None
    now = datetime.now(zone) if zone else datetime.now().astimezone()
    name = timezone if zone else (now.tzname() or "local")
    return now.strftime("%A %Y-%m-%d %H:%M") + f" ({name}, UTC{now.strftime('%z')})", name


MAX_VARIATIONS = 8
MAX_DOCUMENTS = 3
MAX_DOCUMENT_CHARS = 100_000


def variation_inputs(schema: dict, arguments: dict, count: int) -> list[dict]:
    """Las entradas de N variaciones: la misma entrada, y con semilla distinta si el modelo tiene `seed`."""
    count = max(1, min(int(count), MAX_VARIATIONS))
    seed = (schema.get("properties") or {}).get("seed")
    if count == 1 or not isinstance(seed, dict):
        return [dict(arguments) for _ in range(count)]
    low = int(seed.get("minimum", 0))
    high = int(min(seed.get("maximum", 2_147_483_647), 2_147_483_647))
    rng = random.Random()
    seeds = [arguments["seed"]] if isinstance(arguments.get("seed"), int) else []
    while len(seeds) < count:
        value = rng.randint(low, high)
        if value not in seeds:
            seeds.append(value)
    return [{**arguments, "seed": value} for value in seeds]


def user_content(
    text: str,
    mode: str,
    attachments: list[dict],
    updates: list[str],
    now: str | None = None,
    skills: list[tuple[str, str, list[str]]] | None = None,
    documents: list[dict] | None = None,
    context: list[str] | None = None,
    refs: list[dict] | None = None,
    elements: list[dict] | None = None,
) -> list[dict]:
    """Bloques del mensaje del usuario: modo, hora actual, novedades de sus generaciones, adjuntos (las imágenes
    también como imagen, para que Claude las vea), los medios del chat que cita con @imagenN (qué URL es cada
    nombre, y las imágenes citadas que no viajan ya como adjunto) y el texto."""
    head = f"<studio_mode>{mode}</studio_mode>"
    if now:
        head += f"\n<studio_time>{now}</studio_time>"
    if updates:
        head += "\n<studio_update>\n" + "\n".join(updates) + "\n</studio_update>"
    for block in context or []:  # brief del proyecto, generación automática
        head += "\n" + block
    blocks: list[dict] = [{"type": "text", "text": head}]
    for a in attachments[:MAX_ATTACHMENTS]:
        kind = (a.get("content_type") or "").split("/")[0] or "file"
        if kind == "image":
            blocks.append({"type": "image", "source": {"type": "url", "url": a["url"]}})
        blocks.append(
            {"type": "text", "text": f"Attached {kind} ({a.get('filename') or 'file'}): {a['url']}"}
        )
    if refs:
        attached = {a["url"] for a in attachments[:MAX_ATTACHMENTS]}
        lines, seen = [], set()
        for r in refs[:MAX_REFS]:
            kind = (r.get("content_type") or "").split("/")[0] or "file"
            lines.append(f"@{r['name']} = {r['url']} ({kind})")
            if kind == "image" and r["url"] not in attached and r["url"] not in seen:
                seen.add(r["url"])
                blocks.append({"type": "image", "source": {"type": "url", "url": r["url"]}})
        blocks.append({"type": "text", "text": "<chat_media>\n" + "\n".join(lines) + "\n</chat_media>"})
    if elements:
        blocks.extend(elements_blocks(elements))
    for slug, body, files in skills or []:  # las que el usuario llamó con /nombre
        blocks.append({"type": "text", "text": skill_block(slug, body, files)})
    for doc in (documents or [])[:MAX_DOCUMENTS]:  # archivos de texto que el usuario adjuntó (.md, .txt)
        name = str(doc.get("name") or "document").replace('"', "'")[:120]
        blocks.append(
            {"type": "text", "text": f'<document name="{name}">\n{doc.get("content", "")}\n</document>'}
        )
    blocks.append({"type": "text", "text": text})
    return blocks


def element_mentions(text: str) -> list[str]:
    """Nombres citados con @nombre en el texto, en minúsculas, en orden y sin repetir (sin las citas a medios del
    chat como @imagen2); quién es cada uno lo decide quien llama, con los elementos que existen."""
    found: list[str] = []
    for name in ELEMENT_MENTION.findall(text or ""):
        name = name.lower()
        if not re.match(REF_NAME, name) and name not in found:
            found.append(name)
    return found


def elements_blocks(elements: list[dict]) -> list[dict]:
    """Los elementos que el usuario cita con @nombre: quién es cada nombre (id, categoría, descripción y URLs
    vigentes de sus imágenes) y sus imágenes, para que Claude los vea y sepa a qué se refiere."""
    blocks: list[dict] = []
    lines = []
    for e in elements[:MAX_ELEMENTS]:
        urls = e.get("image_urls") or []
        lines.append(
            f"@{e['name']} = element {e['id']} ({e.get('category') or 'other'}): {e.get('description') or ''}"
            + "".join(f"\n  image {i}: {u}" for i, u in enumerate(urls, 1))
        )
        blocks.extend({"type": "image", "source": {"type": "url", "url": u}} for u in urls[:2])
    blocks.append({"type": "text", "text": "<studio_elements>\n" + "\n".join(lines) + "\n</studio_elements>"})
    return blocks


def auto_note(left_usd: float) -> str:
    """Aviso de que la generación automática está activa y cuánto queda del tope."""
    return (
        f'<studio_auto_generate remaining_usd="{left_usd:.2f}">The user turned on auto-generation: every '
        "proposal whose total price fits in the remaining budget starts right away, without a click. Propose only "
        "what the user asked for, keep it within the budget, and say what you launched. Proposals that do not fit "
        "wait for the user's click as usual.</studio_auto_generate>"
    )


async def run_turn(
    client: anthropic.AsyncAnthropic,
    model: str,
    effort: str,
    history: list[dict],
    tools: Toolbox,
    turn: Turn,
    timezone: str | None = None,
) -> AsyncIterator[dict]:
    """Corre una vuelta del agente sobre `history` (que ya termina en el mensaje del usuario) y emite eventos
    para la UI. Cada respuesta completa de Claude (y los resultados de sus herramientas) se añade a
    `turn.messages`; si algo falla a medias, lo ya añadido forma pares completos y se puede guardar."""
    params: dict = {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": SYSTEM,
        "tools": [*TOOLS, *web_tools(model, timezone)],
        # Caché automática del último bloque: cada vuelta reutiliza el prefijo de la conversación.
        "cache_control": {"type": "ephemeral"},
    }
    if model != "claude-haiku-4-5":  # Haiku 4.5 no acepta effort ni pensamiento adaptativo
        params["thinking"] = {"type": "adaptive"}
        params["output_config"] = {"effort": effort}
    for _ in range(MAX_ROUNDS):
        async with client.messages.stream(messages=history + turn.messages, **params) as stream:
            async for event in stream:
                if event.type == "content_block_start" and event.content_block.type in (
                    "tool_use",
                    "server_tool_use",
                ):
                    name = event.content_block.name
                    yield {"type": "tool", "name": name, "label": TOOL_LABELS.get(name, name)}
                elif event.type == "content_block_delta" and event.delta.type == "text_delta":
                    yield {"type": "text", "text": event.delta.text}
            response = await stream.get_final_message()
        cost = usage_usd(model, response.usage)
        turn.cost_usd += cost
        yield {"type": "usage", "cost_usd": round(turn.cost_usd, 6)}
        content = [block.to_dict() for block in response.content]
        if response.stop_reason == "refusal":
            turn.error = "Claude declined this request"
            return
        uses = [b for b in response.content if b.type == "tool_use"]
        if response.stop_reason == "max_tokens" and uses:
            turn.error = "The answer was cut off; ask again with a shorter request"
            return
        if response.stop_reason == "pause_turn" or not uses:
            turn.messages.append({"role": "assistant", "content": content})
            if response.stop_reason == "pause_turn":
                continue
            return
        results = []
        asked = False
        for use in uses:
            if use.name == "ask_user":
                question, error = parse_question(use.input)
                result = {"error": error} if error else {"shown": True, "note": QUESTION_NOTE}
                proposal = None
                if question:
                    asked = True
                    yield {"type": "question", "question": {**question, "id": use.id}}
            else:
                result, proposal = await call_tool(tools, use.name, use.input)
            if proposal:
                proposal = {**proposal, "tool_use_id": use.id}
                turn.proposals.append(proposal)
                yield {"type": "proposal", "proposal": proposal}
            results.append(tool_result(use.id, result))
        # La llamada y sus resultados entran juntos: una conversación guardada nunca deja un tool_use sin
        # respuesta (la API rechazaría la siguiente vuelta).
        turn.messages.append({"role": "assistant", "content": content})
        turn.messages.append({"role": "user", "content": results})
        if asked:  # la pregunta queda en pantalla: la vuelta termina hasta que el usuario responda
            return
    turn.error = "Stopped after too many steps; send another message to continue"


def tool_result(tool_use_id: str, result: dict) -> dict:
    """Resultado de una herramienta para Claude: JSON y, si trae `_blocks`, también sus imágenes."""
    blocks = result.pop("_blocks", None) if isinstance(result, dict) else None
    text = json.dumps(result, ensure_ascii=False)
    content: str | list = [{"type": "text", "text": text}, *blocks] if blocks else text
    return {
        "type": "tool_result", "tool_use_id": tool_use_id, "content": content,
        **({"is_error": True} if "error" in result or "errors" in result else {}),
    }  # fmt: skip


def strip_images(messages: list[dict]) -> list[dict]:
    """El historial que se guarda sin las imágenes base64 de los resultados de herramientas (fotogramas de
    `review_generation`, `chain_shot`): se ven en el turno en que se pidieron y luego se cambian por una nota, para
    que no se acumulen ni se reenvíen en cada mensaje. El texto del resultado (tiempos, ajustes) se conserva."""
    out = []
    for m in messages:
        content = m.get("content")
        if not isinstance(content, list):
            out.append(m)
            continue
        blocks = []
        for b in content:
            inner = b.get("content") if isinstance(b, dict) and b.get("type") == "tool_result" else None
            if isinstance(inner, list):
                kept = [
                    x
                    for x in inner
                    if not (x.get("type") == "image" and x.get("source", {}).get("type") == "base64")
                ]
                if len(kept) != len(inner):
                    n = len(inner) - len(kept)
                    kept.append({"type": "text", "text": f"[{n} image(s) shown in that turn and removed from the "
                                                          "history; call the tool again to look at them]"})  # fmt: skip
                    b = {**b, "content": kept}
            blocks.append(b)
        out.append({**m, "content": blocks})
    return out


QUESTION_NOTE = "Shown to the user with clickable options. Stop now; their answer is their next message."


SAMPLE_ID = re.compile(r"[a-z0-9-]{1,40}/[a-z0-9-]{1,60}")


def parse_question(args: Any) -> tuple[dict | None, str | None]:
    """Pregunta de `ask_user` validada: texto y de 2 a 4 opciones con etiqueta (detalle y muestra opcionales).
    `sample` nombra una imagen de web/public/samples; si no tiene esa forma, la opción sale sin imagen."""
    if (
        not isinstance(args, dict)
        or not isinstance(args.get("question"), str)
        or not args["question"].strip()
    ):
        return None, "`question` is required"
    options = []
    for o in args.get("options") or []:
        label = o.get("label") if isinstance(o, dict) else o
        if isinstance(label, str) and label.strip():
            detail = o.get("detail") if isinstance(o, dict) and isinstance(o.get("detail"), str) else None
            sample = o.get("sample") if isinstance(o, dict) else None
            option = {"label": label.strip()[:80], **({"detail": detail.strip()[:200]} if detail else {})}
            if isinstance(sample, str) and SAMPLE_ID.fullmatch(sample):
                option["sample"] = sample
            options.append(option)
    if not 2 <= len(options) <= 4:
        return None, "Give 2 to 4 options, each with a `label`"
    return {"question": args["question"].strip()[:300], "options": options}, None


def with_user_turn(messages: list[dict], user_msg: dict) -> list[dict]:
    """Añade el mensaje del usuario. Si el chat termina en los resultados de una vuelta que paró en una
    pregunta (`ask_user`), van en el mismo mensaje: la API no admite dos mensajes de usuario seguidos."""
    if messages and messages[-1]["role"] == "user":
        return [*messages[:-1], {"role": "user", "content": [*messages[-1]["content"], *user_msg["content"]]}]
    return [*messages, user_msg]


async def call_tool(tools: Toolbox, name: str, args: Any) -> tuple[dict, dict | None]:
    """Ejecuta una herramienta con entrada validada a mano: un error vuelve a Claude como resultado."""
    if not isinstance(args, dict):
        return {"error": "Invalid tool input"}, None
    try:
        if name == "find_models":
            task = args.get("task")
            if not isinstance(task, str) or not task.strip():
                return {"error": "`task` is required"}, None
            output = args.get("output") if args.get("output") in ("video", "image") else None
            limit = args.get("limit") if isinstance(args.get("limit"), int) else 5
            return await tools.find_models(task[:500], output, max(1, min(limit, 8))), None
        if name == "get_model":
            if not isinstance(args.get("model_id"), str):
                return {"error": "`model_id` is required"}, None
            return await tools.get_model(args["model_id"]), None
        if name == "propose_generation":
            model_id, arguments, title = args.get("model_id"), args.get("input"), args.get("title")
            items = args.get("items")
            if items is not None:
                if (
                    not isinstance(items, list)
                    or not 2 <= len(items) <= MAX_VARIATIONS
                    or not all(isinstance(i, dict) and isinstance(i.get("input"), dict) for i in items)
                ):
                    return {"error": f"`items` takes 2 to {MAX_VARIATIONS} objects with an `input`"}, None
                if not isinstance(model_id, str):
                    return {"error": "`model_id` is required"}, None
                clean = [{"title": str(i.get("title") or "")[:80], "input": i["input"]} for i in items]
                links = [shot_link(i) for i in items]
                extra = {"links": links} if any(links) else {}
                return await tools.propose(model_id, None, str(title or "")[:120], 1, clean, **extra)
            if not isinstance(model_id, str) or not isinstance(arguments, dict):
                return {"error": "`model_id` and `input` (or `items`) are required"}, None
            variations = args.get("variations", 1)
            if not isinstance(variations, int) or not 1 <= variations <= MAX_VARIATIONS:
                return {"error": f"`variations` must be an integer from 1 to {MAX_VARIATIONS}"}, None
            link = shot_link(args)
            extra = {"links": [link] * variations} if link else {}
            return await tools.propose(model_id, arguments, str(title or "")[:120], variations, **extra)
        if name == "list_skills":
            return (await tools.list_skills() if tools.list_skills else {"skills": []}), None
        if name == "use_skill":
            if not isinstance(args.get("name"), str) or tools.use_skill is None:
                return {"error": "`name` is required"}, None
            return await tools.use_skill(args["name"].lstrip("/")), None
        if name == "read_skill_file":
            skill, path = args.get("name"), args.get("path")
            if not isinstance(skill, str) or not isinstance(path, str) or tools.read_skill_file is None:
                return {"error": "`name` and `path` are required"}, None
            return await tools.read_skill_file(skill.lstrip("/"), path), None
        if name == "list_elements":
            if tools.list_elements is None:
                return {"elements": []}, None
            return await tools.list_elements(), None
        if name in tools.director:
            return await tools.director[name](args)
    except Exception as exc:  # noqa: BLE001 - el agente ve el error y decide
        return {"error": str(exc)[:500]}, None
    return {"error": f"Unknown tool {name}"}, None


def shot_link(args: dict) -> dict | None:
    """Toma de la lista a la que va una propuesta (o un item): `{shot_id, role}` o None."""
    shot_id = args.get("shot_id")
    if not isinstance(shot_id, str) or not shot_id.strip():
        return None
    return {"shot_id": shot_id.strip(), "role": "board" if args.get("shot_role") == "board" else "take"}


def sse(event: dict) -> bytes:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode()


def chat_title(text: str) -> str:
    words = " ".join(text.split())
    return (words[:60] + "…") if len(words) > 60 else (words or "New chat")


def visible_messages(messages: list[dict], proposals: dict[str, dict]) -> list[dict]:
    """La conversación como la ve la UI: mensajes del usuario (texto y adjuntos) y del agente (texto y
    propuestas), sin pensamiento, llamadas internas ni resultados de herramientas."""
    out: list[dict] = []
    for msg in messages:
        content = msg["content"]
        if msg["role"] == "user":
            if all(b.get("type") == "tool_result" for b in content):
                continue
            texts = [b["text"] for b in content if b.get("type") == "text"]
            attachments = [
                t.split(": ", 1)[1] for t in texts[1:-1] if t.startswith("Attached ") and ": " in t
            ]  # fmt: skip
            documents = [t.split('"', 2)[1] for t in texts[1:-1] if t.startswith('<document name="')]
            item = {"role": "user", "text": texts[-1] if texts else "", "attachments": attachments}
            if attachments:  # tipo de cada adjunto («Attached video (…): URL»), para numerarlos en la UI
                item["attachment_kinds"] = [
                    t.split(" ", 2)[1] for t in texts[1:-1] if t.startswith("Attached ") and ": " in t
                ]  # fmt: skip
            if documents:
                item["documents"] = documents
            out.append(item)
            continue
        parts = []
        for b in content:
            if b.get("type") == "text" and b.get("text"):
                if parts and parts[-1]["type"] == "text":
                    # Dentro de una misma respuesta, las citas parten el texto en bloques: se leen como uno.
                    parts[-1] = {"type": "text", "text": parts[-1]["text"] + b["text"]}
                elif b["text"].strip():
                    parts.append({"type": "text", "text": b["text"]})
            elif (
                b.get("type") == "tool_use"
                and b.get("name") in ("propose_generation", "create_element_from_generation")
                and b["id"] in proposals
            ):
                parts.append({"type": "proposal", "proposal": proposals[b["id"]]})
            elif b.get("type") == "tool_use" and b.get("name") == "ask_user":
                question, _ = parse_question(b.get("input"))
                if question:
                    parts.append({"type": "question", "question": {**question, "id": b["id"]}})
        sources = [
            {"url": c["url"], "title": c.get("title") or c["url"]}
            for b in content if b.get("type") == "text"
            for c in b.get("citations") or [] if isinstance(c, dict) and c.get("url")
        ]  # fmt: skip
        if sources:
            parts.append({"type": "sources", "sources": sources})
        if not parts:
            continue
        if out and out[-1]["role"] == "assistant":  # varias rondas de una vuelta: un solo mensaje
            out[-1]["parts"].extend(parts)
        else:
            out.append({"role": "assistant", "parts": parts})
    for msg in out:  # las fuentes de todas las rondas, juntas al final y sin repetir
        if msg["role"] != "assistant":
            continue
        seen: dict[str, dict] = {}
        for part in msg["parts"]:
            for src in part.get("sources", []) if part["type"] == "sources" else []:
                seen.setdefault(src["url"], src)
        msg["parts"] = [p for p in msg["parts"] if p["type"] != "sources"]
        if seen:
            msg["parts"].append({"type": "sources", "sources": list(seen.values())[:12]})
    return out
