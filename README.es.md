# HF Studio

**Tu estudio de IA para video, imagen, audio y 3D.**

[![CI](https://github.com/Jjat00/hf-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/Jjat00/hf-studio/actions/workflows/ci.yml)
[![M8ven Score](https://m8ven.ai/badge/mcp/jjat00/hf-studio)](https://m8ven.ai/mcp/jjat00/hf-studio)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-green.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-89%20herramientas-8A2BE2.svg)](#conectar-agentes-mcp)

**Español** · [English](README.md) · [Web y ejemplos](https://hf-studio.jjato.com)

Tu propio estudio de video, imagen, audio y 3D con IA sobre las APIs de [Higgsfield](https://docs.higgsfield.ai),
[APIMart](https://apimart.ai), [KIE](https://kie.ai), [fal.ai](https://fal.ai) y
[ElevenLabs](https://elevenlabs.io/docs): 402 modelos, y cada generación sale por el proveedor más barato del que
tengas clave. Una **API** y un **servidor MCP** para que tus agentes (Claude Code, Codex, Claude Desktop, ChatGPT…)
generen por ti, y una **interfaz web** para hacerlo a mano. Todo comparte la misma biblioteca. Con tus propias claves:
sin suscripción, pagas a los proveedores solo lo que generas.

![Portada de HF Studio: modelos destacados, AI Influencer, Apps de un clic y accesos](docs/img/portada.webp)

## Por qué

- **El proveedor más barato para cada video e imagen:** el mismo modelo por Higgsfield, APIMart o KIE, cotizado en todos, con
  un respaldo seguro (ver [Más barato con varios proveedores](#más-barato-con-varios-proveedores)).
- **Un solo lugar para 146 modelos de Higgsfield** (Seedance 2.6, Seedance 2.5, Kling 4.0, MAGI-2, MiniMax H3, Wan, HappyWan, PixVerse, LTX,
  Grok Imagine, Soul, Ideogram, Recraft…), que se buscan por lo que hacen (texto a video, fotograma inicial y final,
  edición de video, transferencia de movimiento…) y no por marca, **más 256 modelos que solo venden APIMart, KIE y
  fal.ai** (Nano Banana, GPT Image, Midjourney, Seedream, FLUX, Veo 3.1, Vidu, Ideogram 4.6 y modelos 3D como Trellis 2,
  Hunyuan3D, Tripo y Meshy).
- **Agentes que cotizan antes de gastar.** Toda herramienta MCP que inicia una generación de pago exige un `quote_id`
  de un solo uso, sacado de una cotización previa de esa misma petición, y el servidor le pide al agente que te
  muestre el costo y espere tu OK.
- **Trabajos persistentes.** Trabajos asíncronos guardados en base de datos, con validación antes de gastar,
  deduplicación, `Idempotency-Key`, una cola local que respeta la concurrencia de tu cuenta y copia local de cada
  resultado (Higgsfield solo los guarda 7 días). Los trabajos de Higgsfield se siguen tras un reinicio; los de audio
  que corta un reinicio quedan como fallidos, no se reanudan.

## Más barato con varios proveedores

El mismo modelo suele venderse en varios proveedores a precios muy distintos. HF Studio puede enviar cada generación
al proveedor más barato que ofrezca **exactamente el mismo modelo y la misma configuración**.

**Ninguna clave es obligatoria por sí sola: necesitas al menos una, de cualquier proveedor.** Con solo APIMart o solo
KIE tienes sus modelos, y HF Studio aloja tus archivos de entrada allí en vez de en Higgsfield (APIMart los guarda 3
días, gratis dentro de su cupo; KIE, 24 horas). Con solo ElevenLabs tienes las funciones de audio. Añade más claves
cuando quieras: cada una puede abaratar las generaciones.

| Proveedor | Clave | Qué aporta |
| --- | --- | --- |
| [Higgsfield](https://higgsfield.ai) | `HF_API_KEY` | Sus 146 modelos, incluidos los propios (Soul, Genjutsu, AI Influencer, Ads Studio…); además aloja gratis tus archivos de entrada |
| [APIMart](https://apimart.ai) | `APIMART_API_KEY` | Suele ser el más barato en Seedance, Wan y Kling Omni/O3; también Grok Image 2.0 y modelos que solo vende él o KIE, como Nano Banana, GPT Image, Midjourney, Veo 3.1, Vidu y SkyReels |
| [KIE](https://kie.ai) | `KIE_API_KEY` | Suele ser el más barato en Hailuo, MiniMax, Kling 2.5/2.6, Kling Motion Control 2.6 y Z-Image, y vende modelos de tienda como Nano Banana, GPT Image, Veo 3.1 Lite, Seedream, Ideogram 3 y avatares que hablan |
| [fal.ai](https://fal.ai) | `FAL_KEY` | Modelos 3D (GLB) desde una imagen o un texto: Trellis 2, Hunyuan3D 3 a 3.6, Tripo H3.1 y H3.5, Meshy 7.1, 7.5 y T3, Seed3D 3.0, en la página `/3d`; Ideogram 4.6, Mischief 2, Fabric 2.0 y los bucles de H3 Max, y FLUX 3.1 (video e imagen) |

- **Modelos que Higgsfield no tiene.** Con una clave de APIMart, KIE o fal.ai, el catálogo ofrece además 256 modelos
  que solo venden esas tiendas (121 de imagen, 117 de video y 18 de 3D), marcados como de tienda en la UI y con
  `store: true` en la API: Nano Banana 1 a 3, 2 Lite y Pro, Imagen 4, GPT Image 1.5 a 2.6, GPT-4o Image, Midjourney
  (hasta V9 y Niji 8), Seedream 3 a 5.5, FLUX.2, FLUX 3, FLUX 3.1 y Kontext, Qwen Image (hasta 3.5), HY Image 3.5, Wan 2.7 Image, MiniMax H3 Image,
  Ideogram 3 y 4.6, canales anteriores de Grok Imagine, Veo 3.1, Gemini Omni, MAGI-2.5, Bach 1.0 Pro, Seedance 1.0 y 2.0 Fast, Mischief 2, Vidu Q3/Q4,
  Hailuo 02 y 2.3, SkyReels V4, Zoe, Muse Video, Wan 2.2/2.5, Kling 2.1, avatares que hablan (Kling AI Avatar,
  InfiniteTalk, OmniHuman, Fabric), escaladores (Topaz y los de KIE) y modelos 3D (Trellis 2, Hunyuan3D 3 a 3.6, Tripo H3.1 y
  H3.5, Meshy 7.1, 7.5 y T3, Seed3D 3.0). Cada familia es un módulo en `src/hf_studio/store/`, con la misma regla de fidelidad y la misma
  cotización que el resto.
- **Cotiza en todos y genera en el más barato.** `/v1/estimate`, la UI y `estimate_cost` muestran cada opción, el
  ahorro frente a Higgsfield y por qué se descartó un proveedor (sin clave, sin saldo o sin equivalente exacto para
  tu configuración). Los precios salen de la tabla pública de cada revendedor, actualizada a diario. El 2026-12-18,
  Seedance 2.0 a 720p y 5 s costaba 0,71 USD en APIMart y 1,51 en Higgsfield.
- **El mismo modelo, nunca un sustituto.** Un ajuste que un proveedor no puede reproducir (una semilla fija, un
  bitrate, una relación de aspecto…) deja fuera a ese proveedor en vez de descartarse.
- **Canales no oficiales, señalados.** Un proveedor puede vender además un canal no oficial más barato del mismo
  modelo (p. ej. `grok-imagine-1.5-video-ext` de APIMart para Grok Imagine 1.5, unas 6 veces más barato). Es una
  opción más, marcada como «canal no oficial»; si falla, el oficial es el respaldo con la regla de aprobación de
  siempre, y una vez apruebas un canal, se envía ese.
- **Cada generación dice cuánto costó.** El historial muestra el proveedor, el modelo en el proveedor (y si el canal
  es no oficial) y el costo en USD (`~` si es estimado); las fallidas no muestran costo.
- **Creaciones con nombre (`@nombre`).** El botón **Nombrar** de cualquier imagen o video generado lo guarda como
  elemento (personaje, lugar o prop) con un nombre; de un video se toma un fotograma. Cítalo con `@nombre` (sin
  importar mayúsculas) en Supercomputer, Cinema Studio o por MCP (`get_element`, `name_generation`) y el modelo
  recibe sus imágenes como referencia y su descripción: `@jake` es siempre el mismo personaje.
- **Elementos de Kling 3.0.** Guarda personajes, productos o lugares en la página **Elementos** (o con
  `create_element`): nombre, descripción y de 2 a 4 imágenes JPG/PNG, guardadas en local y compartidas entre la UI y
  tus agentes. Elígelos en Kling 3.0 (hasta 3) y cítalos en el prompt con `@nombre`. Salen por APIMart y KIE (KIE
  además pide fotograma inicial); la API pública de Higgsfield no permite crear ni leer elementos, así que esos
  pedidos no van por Higgsfield.
- **Respaldo sin cobros dobles.** Si un proveedor rechaza el pedido o la tarea falla sin cobrar, el siguiente se
  prueba solo si cuesta lo mismo o menos que lo aprobado; si no, la generación espera tu aprobación. Un envío que pudo
  llegar al proveedor (timeout, respuesta dudosa) nunca se reintenta en ninguno.
- **Precios comprobados antes de enviar.** APIMart y KIE se cotizan con tablas locales, así que se recotizan justo
  antes de cada envío; las cotizaciones de Higgsfield se reutilizan 15 minutos y se piden de nuevo después. Antes del
  primer envío automático se rehace el plan entero con los precios de ese momento. La generación se detiene a esperar
  tu aprobación cuando el precio comprobado supera el tope aprobado, cuando el precio pasa a ser desconocido y no
  aceptaste un costo desconocido para esa opción, o cuando una retención inicial (algunos proveedores retienen más de
  lo que cobran y devuelven la diferencia) supera la que aprobaste. Si aceptaste un costo desconocido sin tope para
  una opción, esa opción puede correr al precio que acabe teniendo; las retenciones siempre se aprueban aparte.
- **Añadir una clave:** `uv run hf-studio providers --add apimart` (o `kie`) la pide, la valida gratis y la guarda;
  `--open NOMBRE` abre la página donde se crea y `hf-studio providers` muestra estado y saldos. La UI tiene la página
  **Proveedores** con los mismos enlaces.
- **Añadir un proveedor (desarrollo):** una subclase de `Provider` en `src/hf_studio/providers/` (comprobar clave,
  enviar, consultar, tabla de precios opcional) con su tabla de modelos, listada en `registry.py`. Setup, la UI, el
  MCP y el worker la recogen de ahí.

## Qué incluye

- **Cinema Studio** (`/cinema`): un espacio de trabajo para películas, organizado como el de Higgsfield. La barra de
  Cinema Studio 4.0 trae tarjetas de película, cámara y movimiento, paleta de color e iluminación, primer y último
  fotograma, y menciones `@imagen1` para tus referencias. Los **proyectos** (`/projects`) guardan el brief, carpetas
  y elementos, y lo que generas va al proyecto activo. El chat **AI Director** (Claude, `ANTHROPIC_API_KEY`
  opcional) escribe el tratamiento, el desglose del guion y la lista de tomas, mantiene los documentos del proyecto
  y revisa fotogramas de tus videos, con skills de dirección incluidas.
- **Supercomputer** (`/supercomputer`): un agente de chat (Claude) que aclara tu idea con preguntas que se
  responden con un clic (las opciones pueden llevar una imagen de muestra), busca y lee modelos, busca en la web y propone generaciones con su precio y proveedor.
  Nunca genera por su cuenta: lo hace tu clic, o la generación automática con el tope en USD que tú pongas. Sigue
  **skills** (`/skills`, formato SKILL.md de Claude) que llamas con `/nombre`.
- **Content Factory** (`/factory`): videos narrados dibujados con código, sin imágenes ni video de IA. Diez formatos
  («¿qué pasaría si…?», explicador rápido y largo, top, noticias, tutorial, comparativa, historia, anuncio de
  producto y uno libre), 11 estilos visuales y 9:16, 16:9 o 1:1. Claude escribe el guion (se cotiza y se aprueba
  antes), la voz es gratis (edge-tts) o de ElevenLabs y los subtítulos van palabra a palabra; las escenas pueden
  llevar gráficas, ecuaciones, curvas, código y 3D. Necesita Node.js 22+.
- **Katana** (`/katana`): recrea un edit de referencia con tu propio sujeto. HF Studio analiza la referencia gratis
  (cortes, destellos, sacudidas, BPM), Claude escribe un plan (se cotiza antes) y el plan se convierte en un Space
  que corres con un presupuesto aprobado. Conserva el lenguaje de la referencia (ritmo, cámara, color, tipografía)
  sin copiarla toma por toma.
- **Editing Room** (`/editing-room`): cambia un momento de tu propio video con IA, como el Editing Room de
  Higgsfield. Subes un video, marcas un tramo en la línea de tiempo y eliges una herramienta: luz, ángulo, mover la
  cámara, cambiar el lugar, cambiar la persona o editar con un prompt. Cada edición se cotiza antes y guarda sus
  versiones; exportar vuelve a poner cada edición en su tramo con el audio original (gratis, en local). Kling 4.0
  Flash para la luz y Seedance 2.5 Flash para el resto.
- **Estudio 3D** (`/3d`): un modelo 3D desde una foto o un texto, con Trellis 2, Hunyuan3D, Tripo o Meshy por fal.ai.
  Los GLB se abren en un visor 3D; la malla de cuadriláteros de Tripo sale en FBX para descargar. Para la mejor malla, una foto de un solo objeto
  con fondo limpio.
- **Primero el borrador, luego 1080p:** Seedance 2.5 Draft hace un borrador barato a 480p y «Pasar a 1080p» renderiza
  esa misma escena a 1080p (Higgsfield o APIMart). Kling 4.5 Preview hace lo mismo: a 480p da un borrador que se
  termina a 1080p en el proveedor que lo hizo (Higgsfield o KIE).
- **Spaces, un lienzo de nodos para generar por pasos** (`/spaces`, inspirado en Magnific Spaces): conecta textos,
  medios, listas y cualquier modelo del catálogo; la salida de cada paso alimenta al siguiente. Cada nodo muestra su
  costo en USD antes de generar y guarda su historial. Clic derecho o `/` para añadir un nodo; arrastra una salida a un
  espacio vacío para añadir el siguiente paso ya conectado.
  - **Corridas en el servidor** («Ejecutar todo» o «Generar este y los siguientes»): se cotiza cada paso, apruebas un
    tope total y la corrida se pausa para preguntarte si un paso no cabe, no tiene precio o su proveedor de respaldo
    cuesta más. Sigue aunque cierres la pestaña y nunca paga dos veces tras un reinicio.
  - **Listas para lotes:** un generador conectado a una lista corre una vez por elemento marcado, y el lote sigue la
    cadena en pares (5 prompts → 5 imágenes → 5 videos).
  - **Herramientas locales gratis** (ffmpeg): primer o último fotograma de un video, combinar videos, mezclar audio
    sobre un video.
  - **Nodos de audio** (ElevenLabs): voz en off con tus voces, efectos de sonido y música.
  - **Nodo Assistant** (Claude, `ANTHROPIC_API_KEY` opcional): escribe o mejora prompts, describe imágenes y redacta
    guiones; su texto alimenta a otros nodos.
  - **Flujos:** publica un lienzo con entradas etiquetadas y córrelo desde Presets llenando un formulario.
- **AI Influencer** (`/influencer`): diseña tu propio personaje por rasgos, con el catálogo de Higgsfield (9 tipos de
  personaje, de normal a animal, y 18 grupos de rasgos: cara, pelo, cuerpo, estilo, accesorios…) y sus 39 ejemplos,
  listos para recrear. Genera la hoja de personaje de dos paneles (primer plano y cuerpo entero) con Soul 2.0, Soul
  Cinema, Sunburst, Flare, Grok Imagine, Qwen Image, Z-Image, Recraft o Ideogram (y, con APIMart o KIE, Nano Banana,
  GPT Image, Seedream, FLUX, Midjourney…: 19 en total), si quieres a partir de tu foto, y luego anímalo con 17 modelos
  de video (Genjutsu y Genjutsu Light copian el movimiento de un video tuyo) y 8 movimientos. Cada paso se cotiza antes de correr.
- **Apps de un clic:** reiluminar, cambiar paleta, cambio de cara, cambio de personaje, reencuadrar, reiluminar video,
  etalonar video y multiplicador de anuncios, cada una un preset de serie sobre un modelo del catálogo: subes,
  ajustas y generas.
- **146 modelos de Higgsfield** (119 de video, 26 de imagen y 1 de referencias personalizadas), cada uno con su JSON
  Schema sacado de la documentación oficial (`hf-studio sync-catalog`; los más nuevos, que solo están en
  open.higgsfield.ai, se escriben a mano y el sync los conserva), y 256 modelos que solo venden APIMart, KIE y fal.ai.
- **Todas las capacidades de video e imagen:** texto a video, imagen a video, fotograma inicial y final, videos de
  referencia, edición y extensión de video, transferencia de movimiento, cambio de objetos y de estilo (Genjutsu: anime,
  stop motion, 3D… con el mismo movimiento y audio, y los estilos vigentes de Higgsfield), texto a imagen, edición de
  imagen y anuncios en imagen (Ads Studio: de 1 a 8 anuncios a partir de un brief y fotos del producto). Se busca
  por capacidad, no por marca.
- **Audio con ElevenLabs (opcional):** cambio de voz en un tramo de un video, con efectos de terror (grave, monstruo,
  fantasma), texto a voz, efectos de sonido, música y aislamiento de voz.
- **Conservar el audio original** en las ediciones de video: HF Studio le pone al resultado el sonido del video de
  entrada (gratis, con ffmpeg), útil cuando el modelo lo devuelve mudo.
- **El costo se ve antes de generar.** En la UI aparece junto al botón. Por MCP, generar exige una cotización previa
  de esa misma petición, de un solo uso. En la API REST, las rutas de ElevenLabs exigen su propia cotización; las de
  Higgsfield ofrecen `/v1/estimate` y `dry_run` y confían en quien tiene la clave `hfs_…`.
- **Trabajos asíncronos y persistentes:** validación antes de gastar créditos, deduplicación, `Idempotency-Key`, cola
  local según la concurrencia de la cuenta, sondeo con backoff, webhooks opcionales y copia local de las salidas
  (Higgsfield solo las guarda 7 días).
- **Biblioteca** en cuadrícula masonry con todo lo generado desde la UI y desde los agentes (con su origen), filtros por
  tipo y una página de detalle por resultado con su configuración completa (modelo, prompt, parámetros, archivos de
  entrada y JSON).
- **Sonoteca:** todos tus sonidos de ElevenLabs (los de HF Studio y las voces generadas en su web, que se importan
  gratis) ordenados por lo que son (voces, gritos, risas, criaturas, ambientes, golpes, objetos y pasos, transiciones,
  música) con título y etiquetas editables, para reutilizarlos sin volver a pagar.
- **Presets** (recetas con variables), **lotes** con cotización total, **recomendador** de modelos en lenguaje
  natural (es/en) y **24 casos de uso** con tutorial paso a paso para la UI y para los agentes.
- **Interfaz bilingüe:** español por defecto e inglés con un clic.

| AI Influencer y Apps | Menús de Funciones y Modelos |
| --- | --- |
| ![Banner de AI Influencer y Apps de un clic](docs/img/influencer-apps.webp) | ![Menú de Video con Funciones y Modelos](docs/img/menu.webp) |
| **Estudio de video** | **Casos de uso** |
| ![Estudio de video con el costo antes de generar](docs/img/estudio-video.webp) | ![Casos de uso](docs/img/casos-de-uso.webp) |
| **Cinema Studio** | **Content Factory** |
| ![Inicio de Cinema Studio con la barra de prompt y las generaciones recientes](docs/img/cinema-studio.webp) | ![Content Factory: formatos, estilos y tus videos](docs/img/content-factory.webp) |
| **Estudio 3D** | **[Web](https://hf-studio.jjato.com)** |
| ![Estudio 3D: un modelo GLB desde una foto o un texto](docs/img/3d.webp) | ![Web de HF Studio: todos los modelos de IA al precio más bajo](docs/img/landing-es.webp) |

## Skills incluidas

HF Studio trae 14 skills en el formato SKILL.md de Claude, en [`src/hf_studio/builtin_skills/`](src/hf_studio/builtin_skills/). Cada instalación las recibe una vez y quedan en `/skills`, donde puedes editarlas o borrarlas (una borrada no vuelve al reiniciar) y sumar las tuyas. Cuando HF Studio mejora una skill, las copias que no editaste se ponen al día al arrancar; las editadas no se tocan. Se llaman con `/nombre` en el chat del Supercomputer.

| Skill | Qué hace |
| --- | --- |
| [`/escena-anime`](src/hf_studio/builtin_skills/escena-anime/SKILL.md) | De una idea simple a una escena de anime 2D dibujada a mano para Kling 4.5 Preview: personajes, lugar, tomas, cámara, luz y sonido. 14 estilos de dibujo y 6 tonos (pelea, persecución, emotivo, comedia, terror, opening) con una muestra de cada uno, y episodios de varios clips. |
| [`/tratamiento`](src/hf_studio/builtin_skills/tratamiento/SKILL.md) | Aterriza una idea vaga en un tratamiento de director y el brief del proyecto. |
| [`/desglose-guion`](src/hf_studio/builtin_skills/desglose-guion/SKILL.md) | Parte un guion en escenas, personajes, lugares y props para producirlo. |
| [`/lista-de-tomas`](src/hf_studio/builtin_skills/lista-de-tomas/SKILL.md) | Convierte una idea en una lista de tomas numerada con su storyboard. |
| [`/plan-de-cobertura`](src/hf_studio/builtin_skills/plan-de-cobertura/SKILL.md) | Los ángulos de una escena (maestro, planos, insertos) para montarla. |
| [`/puesta-en-escena`](src/hf_studio/builtin_skills/puesta-en-escena/SKILL.md) | Dónde está cada personaje y la cámara para que las tomas casen. |
| [`/look-y-color`](src/hf_studio/builtin_skills/look-y-color/SKILL.md) | Define el look visual y la paleta del proyecto con fotogramas de prueba. |
| [`/character-sheet`](src/hf_studio/builtin_skills/character-sheet/SKILL.md) | Una hoja de personaje 16:9 (cuerpo y rostro) para reutilizar el mismo personaje. |
| [`/biblia-continuidad`](src/hf_studio/builtin_skills/biblia-continuidad/SKILL.md) | Mantiene iguales caras, vestuario y props de una toma a otra. |
| [`/revision-dailies`](src/hf_studio/builtin_skills/revision-dailies/SKILL.md) | Revisa lo generado, elige la mejor toma y propone solo lo que hay que rehacer. |
| [`/spot-publicitario`](src/hf_studio/builtin_skills/spot-publicitario/SKILL.md) | Un comercial de 6, 15 o 30 s con gancho, producto héroe y cierre de marca. |
| [`/trailer-teaser`](src/hf_studio/builtin_skills/trailer-teaser/SKILL.md) | Tráiler o teaser de una historia en tres actos de intensidad. |
| [`/videoclip`](src/hf_studio/builtin_skills/videoclip/SKILL.md) | Un video musical con tomas sincronizadas a las secciones y el tempo de la canción. |
| [`/entregables-plataforma`](src/hf_studio/builtin_skills/entregables-plataforma/SKILL.md) | Las versiones de una pieza para Reels, TikTok, Shorts, YouTube o cine. |

## Requisitos

Funciona nativo en Windows, macOS y Linux (y en WSL). El CI prueba el backend en los tres.

- Python 3.12+ y [uv](https://docs.astral.sh/uv/)
- Node.js 20+ y [pnpm](https://pnpm.io/) (para la UI)
- [ffmpeg](https://ffmpeg.org/) con `ffprobe` (cambio de voz, audio original y aislamiento; también en las pruebas).
  Linux: `sudo apt install ffmpeg`. Windows: `winget install ffmpeg`. macOS: `brew install ffmpeg-full`, porque la
  fórmula `ffmpeg` normal no trae el filtro `rubberband` de los efectos de voz (HF Studio encuentra `ffmpeg-full` solo
  y avisa al arrancar si falta el filtro).
- **Al menos una clave de proveedor, de cualquiera** (generar consume tus créditos en ese proveedor):
  - Higgsfield ([console.higgsfield.ai](https://console.higgsfield.ai)), APIMart ([apimart.ai](https://apimart.ai)) o
    KIE ([kie.ai](https://kie.ai)) para video e imagen; con varias, cada generación va al más barato (ver
    [Más barato con varios proveedores](#más-barato-con-varios-proveedores)).
  - fal.ai ([fal.ai/dashboard/keys](https://fal.ai/dashboard/keys)) para modelos 3D, FLUX 3.1, Ideogram 4.6, Mischief 2 y Fabric 2.0.
  - ElevenLabs ([elevenlabs.io/app/settings/api-keys](https://elevenlabs.io/app/settings/api-keys)) para voz, efectos y
    música. Vale con saldo de pago por uso o con un plan.
  - Opcional: una clave de Anthropic (`ANTHROPIC_API_KEY`) para lo que usa Claude (Supercomputer, el Director de IA,
    los guiones de Content Factory, los planes de Katana y el nodo Assistant de Spaces).
- Node.js 22+ para Content Factory.

## Puesta en marcha

```bash
git clone https://github.com/Jjat00/hf-studio.git
cd hf-studio
./dev.sh        # macOS, Linux, WSL
.\dev          # Windows (cmd o PowerShell)
```

Los dos son atajos de `uv run hf-studio start`, que funciona igual en Windows, macOS y Linux.

La primera vez pide tus claves (Higgsfield, APIMart, KIE, fal.ai y ElevenLabs; Enter salta cualquiera, pero hace falta al
menos una), las valida sin gastar créditos, crea `.env` y la clave de la UI, instala las dependencias y arranca todo.
Para añadir una clave más tarde, ejecuta `uv run hf-studio providers --add NOMBRE` o ponla en `.env` y reinicia.

- UI web: http://localhost:3000
- API y documentación interactiva: http://127.0.0.1:8787/docs

¿Solo lo vas a usar desde tus agentes? `./dev.sh api` (en Windows `.\dev api`, o en cualquier sistema
`uv run hf-studio start --api-only`) arranca solo la API, sin Node.js. Luego conecta tu agente con
una línea (ver [Conectar agentes](#conectar-agentes-mcp)):

```bash
uv run hf-studio connect claude-code     # o: codex, claude-desktop, json
```

¿Lo instala un agente de IA? Pásale [AGENTS.md](AGENTS.md).

### Comandos

| Comando | Uso |
| --- | --- |
| `hf-studio start [--api-only]` | Prepara todo la primera vez y arranca la API y la UI (o solo la API); `./dev.sh` y `dev.cmd` lo ejecutan |
| `hf-studio setup [--no-input]` | Primera puesta en marcha: `.env`, validación de la clave y clave de la UI (la ejecuta `start`) |
| `hf-studio connect CLIENTE [--print]` | Registra el MCP en `claude-code` o `codex`, o imprime la configuración (`claude-desktop`, `json`) |
| `hf-studio serve` | Arranca la API y el worker |
| `hf-studio cloud` | Arranque de la imagen Docker: API y UI compilada detrás de `STUDIO_PASSWORD` |
| `hf-studio mcp` | Servidor MCP por stdio |
| `hf-studio create-key NOMBRE` · `list-keys` · `revoke-key NOMBRE` | Claves `hfs_…` por cliente (UI, Claude Code, Codex…) |
| `hf-studio see-all NOMBRE [--off]` | Deja que un cliente vea y gestione las generaciones de todos (pensado para la UI) |
| `hf-studio keep-source-audio ID` | Pone a una edición ya hecha el audio de su video de origen |
| `hf-studio providers [--add NOMBRE \| --open NOMBRE]` | Estado y saldo de los proveedores; añade una clave o abre la página para crearla |
| `hf-studio check-credentials` | Valida las claves de todos los proveedores sin gastar |
| `hf-studio sync-catalog` | Regenera `catalog.json` desde docs.higgsfield.ai |

### Desplegarlo en tu propia nube

El `Dockerfile` arma una sola imagen con la API, la UI ya compilada y ffmpeg. Arranca con `hf-studio cloud`, que sirve la
UI en `$PORT` y deja la API en `127.0.0.1` dentro del contenedor. Tus claves solo viven en las variables de entorno de
tu servidor.

- **`STUDIO_PASSWORD` es obligatoria** (12 caracteres o más): la UI queda en internet y gasta tus créditos, así que cada
  página y cada llamada a la API la piden. Sin ella el contenedor no arranca.
- Al menos una clave de proveedor: `HF_API_KEY`, `APIMART_API_KEY`, `KIE_API_KEY`, `FAL_KEY` o `ELEVENLABS_API_KEY` (cualquiera;
  `ANTHROPIC_API_KEY` es opcional), como en `.env.example`.
- Monta un volumen en `/data` (base SQLite y tus archivos). Sin él, cada redespliegue empieza vacío.

En **Railway**: crea un proyecto desde este repositorio (lee `railway.json`), añade las variables de arriba y un volumen
montado en `/data`, y pon `RAILWAY_RUN_UID=0` para que el contenedor pueda escribir en él. Cualquier host con Docker
sirve igual:

```bash
docker build -t hf-studio .
docker run -p 3000:3000 -v hf-studio-data:/data \
  -e KIE_API_KEY=... -e STUDIO_PASSWORD=... hf-studio   # o HF_API_KEY, APIMART_API_KEY…
```

En este modo no se usan webhooks (los trabajos se sondean) y los agentes MCP siguen conectándose a un HF Studio local.

### Claves y acceso

Cada cliente tiene su propia clave `hfs_…` y por defecto solo ve sus generaciones. Las credenciales de Higgsfield y
ElevenLabs solo las conoce la API.

> **Aviso:** el proxy de la UI no autentica a quien la visita, así que con `see-all` cualquiera que alcance el
> servidor Next puede ver, borrar y lanzar generaciones. `pnpm dev` y `pnpm start` escuchan solo en `127.0.0.1`; no lo
> expongas a otras máquinas sin poner autenticación delante. Para ponerlo en línea, usa `hf-studio cloud` con
> `STUDIO_PASSWORD` ([Desplegarlo en tu propia nube](#desplegarlo-en-tu-propia-nube)).

## Conectar agentes (MCP)

Con la API en marcha (`hf-studio start`, `./dev.sh` o `.\dev`), lo más fácil es **pedirle a tu agente que se conecte
solo**. Pega esto en Claude Code, Codex u otro agente (la página MCP de la UI lo trae con tu ruta real ya puesta):

```text
Conecta a ti mismo (este agente) el servidor MCP de HF Studio. Está instalado en: /ruta/absoluta/a/hf-studio

1. Comprueba que su API está en marcha: GET http://127.0.0.1:8787/health debe responder {"ok": true, ...}. Si no responde, pídeme que la arranque con `uv run hf-studio start` en esa carpeta y espera.
2. Regístralo con el comando de tu cliente:
   - Claude Code: uv run --directory '/ruta/absoluta/a/hf-studio' hf-studio connect claude-code
   - Codex: uv run --directory '/ruta/absoluta/a/hf-studio' hf-studio connect codex
   - Otro cliente MCP: uv run --directory '/ruta/absoluta/a/hf-studio' hf-studio connect json, y añade la configuración que imprime a tu configuración de MCP.
   El comando crea una clave solo para ti. Si dice que hf-studio ya está registrado, pregúntame antes de quitar el registro anterior. Si tu sandbox no te deja ejecutarlo, muéstrame el comando para que lo ejecute yo.
3. Dime que te reinicie para que cargues las herramientas.
4. Lee la sección "Use it through MCP" del AGENTS.md de esa carpeta. Regla clave: antes de generar, cotiza, dime el costo y espera mi OK.
```

O hazlo tú: un comando crea la clave del agente y registra el servidor:

```bash
uv run hf-studio connect claude-code     # ejecuta `claude mcp add` por ti
uv run hf-studio connect codex           # ejecuta `codex mcp add` por ti
uv run hf-studio connect claude-desktop  # imprime el JSON para claude_desktop_config.json
uv run hf-studio connect json            # imprime la configuración para otro cliente MCP por stdio
```

Con `--print` imprime el comando o la configuración (con una clave nueva) en vez de registrarlo. Si la CLI del agente
no está instalada, no se registra nada: imprime el comando, con su clave nueva, para ejecutarlo donde esté esa CLI.
Desde WSL, `claude-desktop` imprime una configuración que entra a WSL con `wsl.exe`, para cuando HF Studio corre en
WSL y Claude Desktop en Windows. Reinicia el cliente después para que cargue las herramientas. Cada conexión
tiene su propia clave `hfs_…` revocable (`codex`, `codex-2`…; ver `hf-studio list-keys`, `revoke-key NOMBRE`) y nunca
se tocan las que ya existen. Si el agente ya tiene `hf-studio`, `connect` se detiene: quítalo antes
(`claude mcp remove hf-studio`). A
mano, el servidor es `uv run --directory /ruta/absoluta/a/hf-studio hf-studio mcp` con
`HF_STUDIO_URL=http://127.0.0.1:8787` y `HF_STUDIO_TOKEN=hfs_…` en su entorno.

Herramientas (93). Todas declaran las cuatro pistas MCP (`readOnlyHint`, `destructiveHint`, `idempotentHint`,
`openWorldHint`) y las que gastan créditos lo dicen en su título, para que el cliente avise antes de usarlas.

| Grupo | Herramientas |
| --- | --- |
| Modelos | `find_models`, `get_model`, `recommend_models`, `list_styles`, `list_model_options` |
| Generar | `upload_media`, `list_uploads`, `delete_upload`, `estimate_cost`, `generate`, `generate_batch` |
| Seguimiento | `get_generation`, `wait_generations`, `show_generations`, `list_generations`, `list_approvals`, `cancel_generation`, `download_outputs`, `approve_fallback` |
| Biblioteca | `favorite_generations`, `hide_generations`, `delete_generation` |
| Proveedores y gasto | `providers_status`, `get_usage` |
| Presets | `list_presets`, `run_preset`, `save_preset`, `delete_preset` |
| Voz (ElevenLabs) | `list_voices`, `change_voice`, `clone_voice`, `design_voice`, `save_voice`, `delete_voice` |
| Voces gratis (edge-tts) | `list_free_voices`, `free_text_to_speech` |
| Audio (ElevenLabs) | `text_to_speech`, `sound_effect`, `compose_music`, `isolate_voice`, `elevenlabs_account` |
| Sonoteca | `list_sounds`, `label_sound`, `import_elevenlabs_history` |
| Reutilizar y elementos (creaciones con nombre, `@nombre`) | `use_output`, `list_elements`, `get_element`, `name_generation`, `create_element`, `delete_element` |
| Skills | `list_skills`, `get_skill` |
| Tarjeta en el chat (MCP Apps) | `generation_preview` (solo la usa la tarjeta, oculta para el modelo) |
| Content Factory | `factory_info`, `write_factory_script` |
| Proyectos (Cinema Studio) | `list_projects`, `get_project`, `create_project`, `update_project`, `delete_project`, `create_folder`, `move_generations`, `list_shots`, `update_shot`, `list_documents`, `get_document`, `create_document`, `update_document`, `delete_document` |
| Katana | `katana_presets`, `katana_create`, `katana_plan`, `katana_get` |
| Editing Room | `editing_room_presets`, `editing_room_create`, `editing_room_get`, `editing_room_edit`, `editing_room_update_edit`, `editing_room_remove_edit`, `editing_room_set_cuts`, `editing_room_frame`, `editing_room_export` |
| Spaces | `list_spaces`, `list_flows`, `get_space`, `create_space`, `update_space`, `delete_space`, `estimate_space_run`, `run_space`, `get_space_run`, `approve_space_run`, `cancel_space_run` |

**Ninguna herramienta MCP genera sin cotizar antes esa misma petición.** `estimate_cost`, y `generate_batch` o `run_preset`
con `dry_run=True`, devuelven el costo y un `quote_id`. `generate`, y los lotes y presets con `dry_run=False`,
exigen ese `quote_id` con los mismos parámetros. Las herramientas de ElevenLabs siguen el mismo patrón: sin
`quote_id` devuelven el costo; con él, generan. Cada cotización vale para una sola ejecución y dura 15 min; un
reintento con la misma `idempotency_key` no vuelve a cobrar. Si el precio está incompleto (falta
`input_video_seconds`, que en los lotes también puede ir por ítem en `hints`), hace falta además
`confirm_unknown_cost=True`, solo cuando el usuario acepta explícitamente un costo desconocido. **Aprobar una
generación pendiente es un paso aparte, sin `quote_id`:** una generación en `awaiting_approval` (su proveedor falló
sin cobrar, o el precio superó lo aprobado) muestra el precio nuevo en `cost_usd` y la retención inicial en
`reserve_usd`; con el OK del usuario, `approve_fallback` recibe `max_usd` (ese precio), `max_reserve_usd` (esa
retención) o, solo si el usuario acepta un costo desconocido, `accept_unknown_cost=True` (sin `max_usd` queda sin
tope; con él, el tope sigue mandando cuando el precio se conoce). HF Studio recotiza al aprobar y responde 409 con
el precio actual si subió. `get_model` devuelve
también `studio_notes`, avisos de HF Studio como que `generate_audio=false` en una edición da un video mudo y cómo
conservar el audio original (`generate` con `keep_source_audio=true`). El MCP no conoce las credenciales de
Higgsfield ni de ElevenLabs, solo su propia clave `hfs_…`. Tampoco puede comprobar que una persona vio el precio:
mostrarlo y esperar el OK le toca al agente, como piden las instrucciones del servidor.

**Spaces sigue la misma regla.** `estimate_space_run` cotiza cada paso y el total y devuelve un `quote_id`;
`run_space` lo exige y usa ese total como tope de la corrida (un `max_total_usd` mayor solo si el usuario lo aprobó).
Repetir `run_space` con el mismo `quote_id` devuelve la misma corrida. Una corrida en `awaiting_approval` muestra el
motivo y el nuevo total en `pause.needed_total_usd`; con el OK del usuario, `approve_space_run`. Un flujo publicado se
corre con `inputs`.

## UI web (`web/`)

Next.js 16 y Tailwind 4, con un look inspirado en higgsfield.ai. El logo, el nombre y las ilustraciones son propios.

![Catálogo de modelos, que se busca por capacidad](docs/img/modelos.webp)

- **Navegación** como la de higgsfield.ai: Explorar, Imagen, Video y Audio abren un menú dividido en **Funciones** y
  **Modelos**; luego vienen MCP, **Agentes** (Supercomputer, Skills, Elementos, Casos de uso, Presets, Apps) y
  **Estudios** (Cinema Studio, Ads Studio, Content Factory, AI Influencer, Genjutsu, Katana, Editing Room), y el resto
  está en **Más**.
- **Portada** (`/`): modelos destacados, una promo con accesos, el banner de AI Influencer, las Apps de un clic, una
  barra de prompt, lo que pueden hacer tus agentes y tus últimas creaciones.
- **Páginas:** Imagen (Crear, con anuncios de Ads Studio · Editar), Video (Crear: texto, fotograma inicial y final,
  referencias · Genjutsu: movimiento, cambio de objetos y cambio de estilo con selector · Editar video · Movimiento), Voz,
  Audio, Sonoteca, Cinema Studio (`/cinema`, con proyectos en `/projects`), Supercomputer (`/supercomputer`, con
  skills en `/skills`), Content Factory (`/factory`), Katana (`/katana`), Editing Room (`/editing-room`), AI Influencer (`/influencer`), 3D (`/3d`), Voces (`/voices`), Elementos (`/elements`), Proveedores (`/providers`), Casos de uso, Presets y
  Apps (con los flujos publicados en `/flows/<id>`), Spaces (`/spaces`), Biblioteca (con detalle en
  `/history/<id>`), Uso (`/usage`: gasto por día, proveedor y modelo, y el saldo de cada proveedor), Modelos
  (`/models`) y MCP.
- **Formularios:** se generan desde el `input_schema` de cada modelo, así que los 402 modelos funcionan sin código
  específico. El formato muestra un rectángulo con su proporción.
- **Voz** (`/voice`): elige un video, marca el tramo sobre la línea de tiempo, busca una voz (tu cuenta o la
  biblioteca pública de ElevenLabs, con escucha previa), añade un efecto y decide cuánto del audio original se oye.
- **Audio** (`/audio`): texto a voz (modelos expresivo v3, estable v2 o económico Flash, con idioma), efectos de
  sonido, música y aislamiento de voz de un video o audio.
- **Proxy:** el navegador solo habla con `/api/studio/*`, un proxy en el servidor de Next que añade la clave
  `hfs_…`. La clave nunca llega al cliente.
- **Casos de uso** (`/use-cases`, datos en `web/src/lib/use-cases.ts`): `?case=<slug>` abre uno y «Usar en el
  estudio» abre el estudio (o Audio) con `?prompt=` ya relleno.
- **Idiomas:** el idioma se guarda en la cookie `hfs-lang`, así que las URLs no cambian. Los textos están en
  `web/src/lib/i18n/dictionaries.ts` y los datos bilingües usan `l("es", "en")`. La API y el MCP siguen en inglés,
  así que la UI traduce en el cliente los presets de serie, las frases de costo y los nombres de flujo del
  catálogo. Los prompts de ejemplo y las opciones de los presets se envían en inglés.

## API REST

Todas las rutas `/v1` requieren `Authorization: Bearer hfs_…`.

| Método | Ruta | Uso |
| --- | --- | --- |
| GET | `/v1/models?capability=&output=&q=` | Catálogo filtrable (lista de capacidades incluida) |
| GET | `/v1/models/{id}` | `input_schema`, notas de uso, `studio_notes`, enlace a docs |
| GET | `/v1/model-styles/{id}` | Estilos vigentes de un modelo que recibe `preset_id` (Genjutsu Restyle) |
| POST | `/v1/uploads` (multipart `file`) | Sube jpg/png/webp/gif/mp4/wav → URL pública |
| POST | `/v1/estimate` `{model, input, hints}` | Costo antes de generar: exacto, aproximado por fórmula o pendiente de medios |
| POST | `/v1/generations` `{model, input, keep_source_audio}` | Encola; 202 nuevo, 200 si se deduplicó. Header `Idempotency-Key` |
| GET | `/v1/generations/{id}?wait=60` | Estado; espera hasta N s a que sea terminal |
| GET | `/v1/generations?ids=a,b&wait=60` | Historial, o espera a que terminen varias |
| POST | `/v1/generations/batch` | Varias generaciones; `dry_run` devuelve el costo por ítem y el total |
| POST | `/v1/generations/{id}/cancel` | Solo en `pending`/`queued` |
| DELETE | `/v1/generations/{id}` | Borra una generación terminada y su copia local |
| GET | `/v1/generations/{id}/files/{name}` | Copia local de la salida |
| GET | `/v1/recommend?task=…` | Modelos sugeridos para una tarea (es/en) con su costo |
| GET/POST/DELETE | `/v1/presets` | Recetas de serie y propias; `POST /v1/presets/{slug}/run` (con `dry_run`) |
| POST | `/v1/presets/from-generation/{id}` | Guardar una generación como preset |
| GET | `/v1/voice/status` | ¿ElevenLabs configurado?, plan y créditos que quedan |
| GET | `/v1/voice/voices?search=&library=` | Voces de la cuenta o de la biblioteca pública |
| POST | `/v1/voice/estimate` · `/v1/voice/changes` | Cambio de voz en un tramo: cotiza (`voice_quote`) y lanza con ella |
| POST | `/v1/voice/clone` | Clonación instantánea (multipart `name`, `consent=true`, `files` de audio o video, `source_generation_ids` o `source_urls`); gratis, ocupa un espacio de voces |
| POST | `/v1/voice/design/estimate` · `/v1/voice/design` · `/v1/voice/design/save` | Voz desde una descripción: cotiza, crea 3 muestras (`GET /v1/voice/previews/{id}`) y guarda la elegida |
| DELETE | `/v1/voice/voices/{voice_id}` | Borra de la cuenta una voz clonada o diseñada |
| GET/PATCH | `/v1/sounds?category=&q=` · `/v1/sounds/{id}` | Sonoteca con recuento por categoría; corregir título, categoría y etiquetas |
| GET/POST/DELETE | `/v1/elements` · `/v1/elements/{id}` | Elementos de Kling 3.0: listar, crear (multipart `name`, `description`, 2 a 4 `files` o `image_urls` propias) y borrar |
| POST | `/v1/elements/from-generations` | Nombrar una creación: un elemento con 1 a 4 salidas terminadas (`name`, `category`, `sources` con `generation_id`, `output_index` y `frame` si es video); gratis |
| POST | `/v1/sounds/import-elevenlabs` | Trae a la sonoteca las voces del historial de ElevenLabs (gratis) |
| POST | `/v1/audio/{servicio}/estimate` · `/v1/audio/{servicio}` | `text-to-speech`, `sound-effects`, `music`, `voice-isolator`: cotiza (`audio_quote`) y lanza con ella |
| GET/POST/PUT/DELETE | `/v1/spaces` · `/v1/spaces/{id}` | Lienzos de nodos (grafo validado, guardado con `version`); `flow` publica uno |
| POST | `/v1/spaces/{id}/runs` | Corrida en el servidor: `dry_run` cotiza cada paso y el total; con `max_total_usd` arranca (`Idempotency-Key`) |
| GET/POST | `/v1/spaces/{id}/runs/{run}` · `…/approve` · `…/cancel` | Seguir, aprobar una pausa (nuevo total) o detener una corrida |
| GET | `/v1/flows` | Flujos publicados con sus entradas |

Estados: `pending` (cola local) → `submitting` → `queued` → `in_progress` → `completed` | `failed` | `nsfw` |
`canceled` | `timed_out`. Cada respuesta incluye `stage` legible, `terminal`, `elapsed_seconds` y
`correlation_id` (para soporte de Higgsfield). Los trabajos de ElevenLabs (`elevenlabs/voice-changer`,
`elevenlabs/text-to-speech`, `elevenlabs/sound-effects`, `elevenlabs/music`, `elevenlabs/voice-isolator`) viven en la
misma tabla y se consultan con las mismas rutas de `/v1/generations`.

Ejemplo, video entre dos imágenes:

```bash
curl -X POST localhost:8787/v1/generations -H "Authorization: Bearer $HFS" -H 'Content-Type: application/json' \
  -d '{"model":"bytedance/seedance-2.0/image-to-video",
       "input":{"image_url":"https://…/inicio.png","end_image_url":"https://…/final.png",
                "prompt":"slow dolly-in","duration":5}}'
```

## Decisiones

- **REST directo (httpx) en lugar del SDK**: el POST de generación no admite idempotencia, así que tras un
  timeout ambiguo **no se reintenta** (el trabajo queda `failed/submission_ambiguous`). El SDK reintenta
  y sondea por su cuenta; aquí ese ciclo lo gobierna el worker con estado en BD.
- **Concurrencia**: Higgsfield responde 400 al llegar al límite y no envía `Retry-After`. Los trabajos esperan en
  `pending` y se envían cuando hay cupo (`HF_MAX_CONCURRENCY`).
- **Webhooks**: sin firma documentada. El webhook solo dispara una consulta autenticada al endpoint de estado
  (no se confía en su payload). Cada trabajo lleva un token propio en la URL. El sondeo sigue como respaldo.
- **Worker en proceso**: un solo proceso basta. El reclamo atómico (`pending → submitting`) evita dobles envíos
  si se levantan varios. Un reinicio a mitad de envío marca el trabajo como ambiguo en vez de repetirlo.
- **ElevenLabs como trabajos locales**: no pasan por el worker de Higgsfield ni ocupan su concurrencia. La API emite
  su propia cotización (de un solo uso, 15 min, ligada al cliente y a la petición) y la canjea de forma atómica; si
  el tramo o la fuente cambiaron desde que se cotizó, no se cobra. Un reinicio marca como fallidos los que quedaron a
  medias.
- **Medios que abre ffmpeg**: solo subidas propias o salidas de generaciones propias, y solo por `file` y `https`
  (nada de URLs arbitrarias, para evitar SSRF). La mezcla de audio nunca cambia la duración de la imagen.
- **Precios de ElevenLabs**: la cotización usa la tarifa de su API de pago por uso (a 2026-09): texto a voz 0,05–0,10
  USD por 1.000 caracteres; cambio de voz, efectos y aislamiento 0,12 USD/min; música 0,15 USD/min.

## Desarrollo

```bash
uv run pytest            # todos los proveedores simulados con httpx.MockTransport: no gasta créditos
uv run ruff check src tests
cd web && pnpm lint && pnpm exec next typegen && npx tsc --noEmit
```

## Contribuir

Los issues y pull requests son bienvenidos. Si HF Studio te sirve, una estrella ayuda a que más gente lo encuentre.

## Licencia

[MIT](LICENSE).

## Aviso

Proyecto personal, no afiliado a Higgsfield, APIMart, KIE, fal.ai ni ElevenLabs. Usa sus APIs públicas con tus propias
claves y tus créditos. Sus nombres y los de los modelos pertenecen a sus dueños.
