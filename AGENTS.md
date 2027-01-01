# AGENTS.md

Guide for AI agents (Claude Code, Codex, Cursor…) working with HF Studio. Humans: see [README.md](README.md).

HF Studio is a self-hosted studio on the Higgsfield (video, image), APIMart and KIE (more video and image models), fal.ai, ImagineArt (its own image models and Frame 1.0 talking video) and ElevenLabs (audio) APIs: a FastAPI backend
(`src/hf_studio/`), an MCP server over stdio (`hf-studio mcp`) and a Next.js UI (`web/`). Generating spends the
owner's credits.

## Set it up for a user

1. Prerequisites: `uv`, and for the UI also Node.js 20+ and `pnpm`. `ffmpeg` is needed for the audio features
   (on macOS `brew install ffmpeg-full`: the plain formula lacks the `rubberband` filter).
2. No key is required on its own: HF Studio needs **at least one, from any provider**. `HF_API_KEY` (Higgsfield,
   format `KEY_ID:KEY_SECRET`, from https://console.higgsfield.ai), `APIMART_API_KEY` or `KIE_API_KEY` generate
   images and video (with several, each generation goes to the cheapest; `uv run hf-studio providers` shows them);
   `IMAGINE_API_KEY` (ImagineArt, from https://platform.imagine.art) adds its own image models
   (ImagineArt 2.0 and 1.5, Z-Image Turbo), image enhance, Frame 1.0 talking video and video upscale;
   `FAL_KEY` (fal.ai) adds 3D models (GLB from an image or a text), Ideogram 4.6, FLUX 3.1, Seedance 2.6, Kling 4.5
   Preview, Meta's Muse 2, Mischief 2, Fabric 2.0 and seamless loops with MiniMax H3 Max;
   `ELEVENLABS_API_KEY` alone enables only audio. Input files are hosted on the first of Higgsfield, APIMart, KIE,
   fal.ai or ImagineArt that has a key (free; `media_host.py`). `ANTHROPIC_API_KEY` is optional and only enables the Assistant node in
   Spaces. **Ask the user which keys they have; never invent, print or commit them.** They go in `.env` (created
   from `.env.example`, git-ignored).
3. Run `uv run hf-studio setup --no-input` once `.env` has at least one key. It validates the keys without spending
   credits (a rejected key is reported and left out; it fails only if none works) and writes the UI key to
   `web/.env.local`. A human can just run `./dev.sh` (Windows: `.\dev`), which asks for the
   keys interactively.
4. Start it with `uv run hf-studio start` (API on `127.0.0.1:8787` and UI on `http://localhost:3000`) or
   `uv run hf-studio start --api-only` (API only, enough for MCP). Same command on Windows, macOS and Linux;
   `./dev.sh` and `dev.cmd` are shortcuts. It is a long-running process: start it in the background. Health check:
   `GET /health`.
5. Connect an agent: `uv run hf-studio connect claude-code` (or `codex`, `claude-desktop`, `json`). It creates a new
   key for that client (never rotates an existing one) and registers the server. `--print` prints the command or
   config (with a new key) instead. If `hf-studio` is already registered, it stops without changes. If the agent's
   CLI is missing, nothing is registered (exit code 0): run the printed command where that CLI is installed. The
   client must be restarted.

## Use it through MCP

- Generations go to the cheapest provider with a key (Higgsfield, APIMart, KIE). `estimate_cost` returns every
  option; a generation in `awaiting_approval` needs the user's OK on its new price (`cost_usd`, and `reserve_usd` if
  the provider holds more upfront). Approving is separate and takes no `quote_id`: `approve_fallback` with `max_usd`
  and `max_reserve_usd`, or `accept_unknown_cost=True` only if the user accepts an unknown cost (no cap without
  `max_usd`). `providers_status` shows keys, balances and the links to sign up or top up.
- Flow: `recommend_models` or `find_models` → `get_model` (read `input_schema` and `studio_notes`) → `upload_media`
  for local files → `estimate_cost` → **tell the user the cost and wait for their OK** → `generate` with that
  `quote_id` → `get_generation` until `terminal` is true → `download_outputs`.
- Every tool that starts a paid run needs a single-use `quote_id` (15 min) from quoting the exact same request. Paid tools say
  "spends credits" in their title. Never pass `confirm_unknown_cost=True` unless the user explicitly accepts an
  unknown price.
- Every output has a short `ref` (`a3f2c1-2`) that the UI shows on each image and video: name results by it, and
  when the user picks one ("I'll take a3f2c1-2"), `find_output` gives its generation id and output index.
- After an ambiguous error, check `list_generations` before calling `generate` again, and reuse the same
  `idempotency_key` when retrying.
- Before generating a sound, search `list_sounds`: reusing one is free.
- Named creations (elements): the user names a character, place or product (the "Nombrar" button on any result, or
  `name_generation`) and cites it as `@name` (any case) in Supercomputer, Cinema Studio or here. `get_element("@name")`
  says who it is and gives the current URLs of its images; `resolve_mentions(model_id, input)` does the rest before
  quoting (puts each `@name`'s images in the model's reference field and rewrites the mention). On Kling 3.0,
  put their `el_…` ids in the model's `elements` field and cite each as `@name` in the prompt; that runs on APIMart
  and KIE only (KIE also needs `image_url`).
- Skills: `list_skills` / `get_skill` read the studio's playbooks (the ones in `builtin_skills/` and the user's own).
- Seedance 2.5 Draft (`bytedance/seedance-2.5-draft/…`, on Higgsfield and APIMart): a cheap 480p draft of a
  Seedance 2.5 video. To get the same scene at 1080p, generate `bytedance/seedance-2.5-draft/final` with
  `draft_generation_id` = the draft's generation id; it runs on the provider that made the draft (within 7 days on
  Higgsfield, 3 on APIMart) and its price is approximate.
- Seedance 2.6 (`bytedance/seedance-2.6/{text-to-video,image-to-video,reference-to-video,video-edit,video-extend}`, on APIMart,
  Higgsfield and fal.ai): the newest Seedance, 720p to 4K, 4 to 30 s; it costs more than 2.5 and has no drafts. Seedance 2.6 Flash
  (`bytedance/seedance-2.6/flash/…`, same five modes, up to 1080p) is about a third of the price; its 480p runs on APIMart only. KIE stopped selling every
  Seedance on 2026-12-18.
- Muse Video 2 with an input video (`meta/muse-video-2/{video-to-video,continue-video}`): set `aspect_ratio` to run it on KIE
  ($0.03 per generated second); with `auto`, continuing runs on Higgsfield (output seconds only) and editing on fal.ai ($0.08, input
  seconds included).
- Kling 4.5 Preview (`kling-video/v4.5-preview/{text-to-video,image-to-video,reference-to-video}`, 3 to 45 s, on Higgsfield, KIE, fal.ai and APIMart; references,
  up to 9 images cited as `@Image1`, on KIE and fal.ai): `resolution: 480p` makes a draft (Higgsfield or KIE);
  `kling-video/v4.5-preview/finalize-draft` with `draft_generation_id` renders it at 1080p on the provider that made it
  (within 7 days on Higgsfield, 14 on KIE).
- MAGI-2.5 (`sand/magi-2.5/{text-to-video,image-to-video,reference-to-video}`) and Bach 1.0 Pro
  (`bach/1.0-pro/{film,ads}/{text-to-video,image-to-video,reference-to-video,video-edit}`, up to 4K) run on APIMart and also
  charge the seconds of reference video; a Bach edit charges twice the source's length.
- Midjourney V9 is `midjourney/imagine/text-to-image` with `version: "9"` (the default is still 7): no `relax` speed, and `hd` and
  `thinking` cost more.
- MiniMax H3 Max Loop (`minimax/h3-max-loop/{text-to-video,image-to-video}`, on fal.ai): seamless loops of 2 to 13 s for
  backgrounds and ambient videos; `duration` takes only 2.125, 4.25, 6.375, 8.5, 10.625 or 12.75.
- Genjutsu Restyle (`higgsfield/genjutsu/restyle/v1.0`) restyles a video and keeps its motion and audio: pick the
  style with `list_styles` and pass its id in `preset_id` (styles change without notice). Prefer Higgsfield's own
  functions over imitating them: AI Influencer (`higgsfield/ai-influencer`) takes `selection` keys from
  `list_model_options`, and its sheet is animated with Genjutsu (Light) motion transfer over a motion video. Ads Studio
  (`higgsfield/ads-studio/v1.0`) makes 1 to 8 ad images from a brief and product photos (`batch_size` = number of images).
- Content Factory (faceless explainer videos rendered locally): `factory_info` → `write_factory_script` without
  `max_usd` quotes Claude's tokens → **the user's OK** → again with `max_usd` → one `generate` per episode with
  `model_id` `hf-studio/content-factory` (quote it first: free with an edge-tts voice, ElevenLabs charges the voice).
- Projects (Cinema Studio): `list_projects` / `create_project`; `generate` with `project_id` (and `folder_id`) saves
  there, `move_generations` moves existing ones; shots (`upsert_shots` creates or updates them with their elements as
  `@name`, `list_shots`, `update_shot`; `generate` with `shot_id` files the result under that shot) and Markdown
  documents (`update_document` takes the `base_version` read with `get_document`; 409 if someone changed it). A short
  film from an outside agent: `create_project` → its script and bible with `create_document` → each character, place
  and prop as an element (`name_generation` or `create_element`) → `upsert_shots` → per shot, `resolve_mentions` on
  its input, then `estimate_cost` → the user's OK → `generate` with `shot_id`. Everything is also plain REST.
- Editing Room (edit moments of the user's own video, like Higgsfield's Editing Room): `editing_room_create` on an
  uploaded video (free, splits it into scenes) → `editing_room_presets` → `editing_room_edit` on a range without
  `max_usd` quotes → **the user's OK** → again with `max_usd` (and `max_reserve_usd`) → `editing_room_get` until the
  version is done → `editing_room_export` (free MP4 with the original audio). Seedance needs ranges of 4 s, Kling 3.
- Spaces (node canvases): `create_space` / `update_space` build one; `estimate_space_run` quotes every step and the
  total (with a `quote_id`), and after the user's OK `run_space` runs it on the server under that budget. A run that
  pauses (`awaiting_approval`) needs the user's OK on `pause.needed_total_usd` before `approve_space_run`.
- In clients that render MCP Apps (Claude Desktop), the tools that start a generation and `show_generations` open
  a card in the chat that follows it and shows the result; the user does not need you to poll just to see it.
- The server instructions (in `src/hf_studio/mcp_server.py`, `INSTRUCTIONS`) are the source of truth.

## Work on the code

```bash
uv run pytest -q                 # Higgsfield and ElevenLabs are mocked: never spends credits
uv run ruff check src tests && uv run ruff format src tests
cd web && pnpm lint && pnpm exec next typegen && npx tsc --noEmit
```

- Map: `api.py` (REST routes), `service.py` (generation logic), `worker.py` (queue and polling),
  `higgsfield.py` (Higgsfield client), `elements.py` (Kling 3.0 elements: local images, refreshed URLs), `providers/` (provider contract in `base.py`, APIMart, KIE, fal.ai and ImagineArt adapters; add a
  provider by writing a `Provider` subclass and listing it in `registry.py`), `voice.py` and `elevenlabs_audio.py` (ElevenLabs audio), `voice_creation.py` (clone a voice from samples or design one from a description, all through the ElevenLabs API), `free_voices.py`
  (free Spanish voices with edge-tts: catalog and cached samples, used by the `/voices` page), `pricing.py`
  (quotes), `usage.py` (spend by day, provider and model for the `/usage` page: quoted price, not the reconciled charge), `mcp_server.py` (MCP tools), `mcp_ui/generation.html` (MCP Apps chat card, plain HTML and JS that talks to the host over postMessage), `setup.py` (first run and `connect`), `launcher.py` (`start`), `store/` (models that only APIMart, KIE, fal.ai or ImagineArt sell, `store: true`, e.g. `three_d.py` for 3D: one module per family with `MODELS`, its
  routes and price; the router offers them to Higgsfield only if the module declares `higgsfield()` (the id and fields Higgsfield uses), and
  then they are not marked `store`. A module may also add cheaper store routes to a
  Higgsfield id, as `seedream.py`, `kling_image.py`, `ltx.py`, `magi.py` and `happywan.py` do; `kling_45.py` adds fal.ai, APIMart and KIE to Kling 4.5 Preview and its draft rules; when fal.ai's price API returns a billing unit instead of the page price, the `DOCUMENTED` figures in `three_d.py` and `ideogram_v46.py` must include it, and that API does not move when a page price changes: compare the pages (`https://fal.ai/models/<endpoint>/llms.txt`) on every update), `catalog.json` (124 model schemas,
  regenerated with `hf-studio sync-catalog`; entries whose `docs_url` is on open.higgsfield.ai are hand-written and kept), `spaces.py` (Spaces canvas: graph validation), `space_runs.py` (server-side runs of a
  canvas with an approved budget), `space_tools.py` (free local tools as catalog models: frame, combine, mix, run with ffmpeg by an
  internal worker-only provider), `factory.py` (Content Factory: the `hf-studio/content-factory` catalog model and its worker-only provider; narrates each scene with edge-tts or ElevenLabs, renders 9:16, 16:9 or 1:1 with a pinned `npx hyperframes` and mixes the voice at -14 LUFS; reports unavailable without Node.js 22+), `factory_formats.py` (video formats: what-if, quick and long explainers, top list, news, tutorial, versus, story, product ad and a custom one; structure, tone, pacing, durations, aspects and whether they search the web), `factory_script.py` (episode script format and `POST /v1/factory/scripts`: Claude with structured output, or with web search and a strict `submit_script` tool when the format researches; technical fields travel in one `data` JSON string and are validated here), `factory_compose.py` (deterministic HyperFrames HTML: data layouts, word-synced captions, WAAPI animations, safe zones per aspect), `factory_rich.py` (technical layouts: KaTeX equations revealed on cue words, function plots, signals with a real FFT spectrum, three.js 3D driven by `hf-seek` with a 2D fallback, diagrams, code; KaTeX and three.js vendored in `factory_assets/vendor`), `factory_math.py` (whitelist expression parser evaluated with numpy, never `eval`; LaTeX checks, FFT, code highlighting, JSON safe inside `<script>`), `factory_styles.py` (the visual styles; bundled OFL fonts in `factory_assets/fonts`, previews in `web/public/factory`), `factory_world.py` (hand-drawn continent outlines for the dot map), `space_audio.py` (Spaces audio nodes: voice, effect and music on ElevenLabs as catalog models), `space_assistant.py` (Spaces
  Assistant node: Claude writes text for other nodes, optional `ANTHROPIC_API_KEY`), `supercomputer.py` (Supercomputer chat agent at `/supercomputer`: Claude with tools to
  find, read and propose models, ask clickable questions, web search and skills; it never generates, the user's click
  does), `skills.py` (Supercomputer skills: SKILL.md parsing and `/name` mentions; stored in the `skills` table), `editing_room.py` (Editing Room: projects on the user's video, scene cuts, edits per range with versions, and the
  free local model `hf-studio/editing-room-export` that retimes each version to its range, matches colour, keeps
  a brushed area if asked, splices frame-accurately and keeps the source audio at -14 LUFS; routes in `api.py` under
  `/v1/editing-room`, serialized per project), `editing_room_tools.py` (its six tools: model per tool and the prompt
  written from the presets in `editing_room_presets.json`, never with a preset's name), `director.py` (AI Director in a Cinema Studio project: shot list, project documents, brief sections and video frames for reviews; its agent tools and routes live in `api.py`; the directing skills ship in `builtin_skills/`).
- Every MCP tool declares `title` and all four hints (`readOnlyHint`, `destructiveHint`, `idempotentHint`,
  `openWorldHint`); `tests/test_mcp_tools.py` pins them. Keep them true to what the handler does.
- `landing/` is the public landing page (static Next.js 16, deployed on Vercel from that folder; media in
  `landing/public/media`, all from approved generations). It is separate from `web/`.
- The UI is Next.js 16, which differs from older versions: read `web/AGENTS.md` before touching `web/`.
- **Every model update also updates the home.** When you add models (from any provider), list the notable new ones
  in the UI's home and menus: the tiles in `web/src/lib/features.ts` and the "models" columns in
  `web/src/lib/menu.ts`, with `badge: "NEW"`. In the same change, remove `"NEW"` from every model that came in an
  earlier update: only the latest update's models are new. Features (pages such as Spaces or Content Factory) keep
  `"NEW"` for 30 days after they ship. Models with an unknown price (no route quotes them) do not go on the home.
- Store routes with no price on purpose (billed by tokens, per output layer, or with an ambiguous rate) return
  `None`, explain why in `Route.notes` and are listed in `UNPRICED` in `tests/test_routes.py`. They quote as
  `unavailable` and only run if the user accepts an unknown cost.
- Do not make real generation calls in tests or checks. Do not expose the UI beyond `127.0.0.1` without
  `STUDIO_PASSWORD`: without it the proxy does not authenticate visitors. To put it online use the `Dockerfile`
  (`hf-studio cloud`, which refuses to start without that password); see "Deploy it to your own cloud" in README.md.
