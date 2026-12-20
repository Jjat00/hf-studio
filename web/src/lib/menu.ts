import {
  AudioLines,
  Bot,
  BookOpen,
  Swords,
  Box,
  Boxes,
  Brush,
  Clapperboard,
  Clock,
  Crop,
  Factory,
  Film,
  ImagePlus,
  Layers,
  type LucideIcon,
  Megaphone,
  Mic,
  Move,
  Music,
  Palette,
  Repeat,
  ScanFace,
  Sparkles,
  SunMedium,
  UserRound,
  Users,
  Video,
  Volume2,
  Wand2,
  Waves,
  Workflow,
  Scissors,
} from "lucide-react";
import { l, type L } from "./i18n";

/**
 * Menús desplegables de la barra, al estilo de Higgsfield (noviembre de 2026): cada sección (Imagen, Video, Audio)
 * abre una fila de tarjetas con arte, dos columnas compactas, «Funciones» y «Modelos» (las cinco primeras y el resto
 * con «Más»), y una franja con lo destacado. Todo apunta a rutas del estudio.
 */
export type MenuEntry = { title: L; description: L; href: string; icon: LucideIcon; badge?: "TOP" | "NEW" };
/** Tarjeta grande de la fila superior del panel (con arte, o con un icono si no hay imagen). */
export type MenuCard = { title: L; href: string; art?: string; icon: LucideIcon };
export type MegaMenu = {
  key: "image" | "video" | "audio" | "agentic" | "studios";
  /** Títulos propios de las columnas (por omisión «Funciones» y «Modelos»); una columna vacía no se muestra. */
  titles?: [L, L];
  href: string;
  cards: MenuCard[];
  features: MenuEntry[];
  models: MenuEntry[];
  /** Franja inferior: lo que se quiere destacar ahora (normalmente el modelo NEW de la última actualización). */
  promo: MenuEntry;
};

const img = (id: string) => `/image?model=${id}`;
const vid = (id: string) => `/video?model=${id}`;

export const MEGA_MENUS: MegaMenu[] = [
  {
    key: "image",
    href: "/image",
    cards: [
      { title: l("Crear imagen", "Create Image"), href: "/image", art: "/art/text-to-image.webp", icon: ImagePlus },
      { title: l("Editar imagen", "Edit Image"), href: "/image?tab=create&mode=edit", art: "/art/image-edit.webp", icon: Brush },
      { title: l("Ads Studio", "Ads Studio"), href: "/image?tab=create&mode=ads", art: "/art/presets/hero-shot.webp", icon: Megaphone },
      { title: l("AI Influencer", "AI Influencer"), href: "/influencer", art: "/art/presets/ai-influencer.webp", icon: UserRound },
    ],
    promo: { title: l("Nano Banana 3", "Nano Banana 3"), description: l("Lo nuevo de Google: texto nítido, edición por objeto, fondo transparente y hasta 8K", "Google's newest: sharp text, object-level edits, transparent backgrounds and up to 8K"), href: img("google/nano-banana-3/text-to-image"), icon: Sparkles },
    features: [
      { title: l("Crear imagen", "Create Image"), description: l("Genera imágenes con IA", "Generate AI images"), href: "/image", icon: ImagePlus },
      { title: l("Editar imagen", "Edit Image"), description: l("Cambia partes de una foto con texto", "Change parts of a photo with text"), href: "/image?tab=create&mode=edit", icon: Brush },
      { title: l("Ads Studio", "Ads Studio"), description: l("Varios anuncios a partir de un brief y tu producto", "Several ads from one brief and your product"), href: "/image?tab=create&mode=ads", icon: Megaphone },
      { title: l("Spaces", "Spaces"), description: l("Lienzo de nodos con flujos repetibles", "Node canvas with repeatable workflows"), href: "/spaces", icon: Workflow },
      { title: l("AI Influencer", "AI Influencer"), description: l("Crea y anima tu propio personaje", "Create and animate your own character"), href: "/influencer", icon: UserRound, badge: "NEW" },
      { title: l("Reiluminar", "Relight"), description: l("Cambia la posición, el color y la intensidad de la luz", "Adjust lighting position, color and brightness"), href: "/presets/relight", icon: SunMedium },
      { title: l("Cambiar paleta", "Change Color Palette"), description: l("Otra paleta, otros tonos, otro ambiente", "Adjust palette, tones and overall mood"), href: "/presets/color-palette", icon: Palette },
      { title: l("Cambio de cara", "Face Swap"), description: l("Cambios de cara realistas", "Create realistic face swaps"), href: "/presets/face-swap", icon: ScanFace },
      { title: l("Cambio de personaje", "Character Swap"), description: l("Pon a tu personaje en otra escena", "Create realistic character swaps"), href: "/presets/character-swap", icon: Repeat },
      { title: l("Reencuadrar", "Reframe"), description: l("Lleva una foto a cualquier formato", "Take a photo to any aspect ratio"), href: "/presets/reframe-image", icon: Crop },
      { title: l("Crear 3D", "Create 3D"), description: l("Un modelo 3D (GLB) desde una foto o un texto", "A 3D model (GLB) from a photo or a text"), href: "/3d", icon: Box, badge: "NEW" },
    ],
    models: [
      { title: l("FLUX 3.1", "FLUX 3.1"), description: l("Lo nuevo de Black Forest Labs, hasta 4K y con 10 referencias, desde 0,015 USD en Fast", "Black Forest Labs' newest, up to 4K and 10 references, from $0.015 on Fast"), href: img("black-forest-labs/flux-3.1/text-to-image"), icon: Sparkles, badge: "NEW" },
      { title: l("Ideogram 4.6 Dev", "Ideogram 4.6 Dev"), description: l("Texto, logos y pósters hasta 4K, desde 0,025 USD", "Text, logos and posters up to 4K, from $0.025"), href: img("ideogram/v4.6-dev/text-to-image"), icon: Brush, badge: "NEW" },
      { title: l("Meshy 7.5", "Meshy 7.5"), description: l("Lo nuevo de Meshy: 3D muy detallado desde una o varias fotos o un texto", "Meshy's newest: highly detailed 3D from one or more photos or a text"), href: "/3d?model=meshy/v7.5/image-to-3d", icon: Box, badge: "NEW" },
      { title: l("Seed3D 3.0", "Seed3D 3.0"), description: l("El 3D de ByteDance, con hasta seis vistas y texturas 8K", "ByteDance's 3D, with up to six views and 8K textures"), href: "/3d?model=bytedance/seed3d-3/image-to-3d", icon: Box, badge: "NEW" },
      { title: l("ImagineArt 2.0", "ImagineArt 2.0"), description: l("El modelo de imagen de ImagineArt, desde 0,045 USD", "ImagineArt's image model, from $0.045"), href: img("imagineart/imagineart-2.0/text-to-image"), icon: Sparkles, badge: "NEW" },
      { title: l("Muse Image 2", "Muse Image 2"), description: l("De Meta: retratos, productos y lugares con detalle, desde 0,005 USD", "From Meta: portraits, products and places in fine detail, from $0.005"), href: img("meta/muse-image-2/text-to-image"), icon: Sparkles },
      { title: l("Nano Banana 3", "Nano Banana 3"), description: l("Hasta 14 referencias, fondo transparente y 8K, desde 0,012 USD", "Up to 14 references, transparent backgrounds and 8K, from $0.012"), href: img("google/nano-banana-3/text-to-image"), icon: Sparkles },
      { title: l("Trellis 2", "Trellis 2"), description: l("Una foto a 3D con textura, desde 0,25 USD", "One photo to textured 3D, from $0.25"), href: "/3d?model=microsoft/trellis-2/image-to-3d", icon: Box },
      { title: l("Tripo H3.5", "Tripo H3.5"), description: l("Lo nuevo de Tripo: 3D desde una foto o un texto, texturas hasta 8K", "Tripo's newest: 3D from a photo or a text, textures up to 8K"), href: "/3d?model=tripo/h3.5/image-to-3d", icon: Box },
      { title: l("Hunyuan3D 3.6", "Hunyuan3D 3.6"), description: l("El 3D más detallado de Tencent, desde una foto o un texto", "Tencent's most detailed 3D, from a photo or a text"), href: "/3d?model=tencent/hunyuan3d-3.6/image-to-3d", icon: Box },
      { title: l("Meshy 7.1", "Meshy 7.1"), description: l("Modelos 3D desde un texto o una foto", "3D models from a text or a photo"), href: "/3d?tab=create&mode=text&model=meshy/v7.1/text-to-3d", icon: Box },
      { title: l("Ideogram 4.6", "Ideogram 4.6"), description: l("Lo nuevo de Ideogram: texto, logos y pósters, desde 0,008 USD", "Ideogram's newest: text, logos and posters, from $0.008"), href: img("ideogram/v4.6/text-to-image"), icon: Brush },
      { title: l("Kling Image 4.0 Series", "Kling Image 4.0 Series"), description: l("De 2 a 10 imágenes coherentes: storyboards y colecciones", "2 to 10 coherent images: storyboards and collections"), href: img("kling-image/v4.0/text-to-image/series"), icon: Layers },
      { title: l("Soul 2 desde una imagen", "Soul 2 Image to Image"), description: l("Retratos y escenas Soul guiados por una foto", "Soul portraits and scenes guided by a photo"), href: img("higgsfield-ai/soul/v2/image-to-image"), icon: ImagePlus },
      { title: l("Kling Image 4.0", "Kling Image 4.0"), description: l("Imágenes realistas y con texto, hasta 8K", "Realistic, text-rich images up to 8K"), href: img("kling-image/v4.0/text-to-image"), icon: ImagePlus },
      { title: l("Kling Long Image", "Kling Long Image"), description: l("Una página de producto o una web en una sola imagen", "A product page or a web page in one tall image"), href: img("kling-image/v4.0/long-image/ecommerce"), icon: Layers },
      { title: l("Seedream 5.5", "Seedream 5.5"), description: l("El nuevo Seedream, con fondo transparente", "The new Seedream, with transparent backgrounds"), href: img("bytedance/seedream-5.5/text-to-image"), icon: ImagePlus },
      { title: l("FLUX 3 Klein", "FLUX 3 Klein"), description: l("FLUX 3 rápido y barato, hasta 4K", "Fast, cheap FLUX 3, up to 4K"), href: img("black-forest-labs/flux-3-klein/text-to-image"), icon: Wand2 },
      { title: l("MiniMax H3 Image", "MiniMax H3 Image"), description: l("Imágenes y ediciones de MiniMax hasta 4K", "MiniMax images and edits up to 4K"), href: img("minimax/h3-image/text-to-image"), icon: ImagePlus },
      { title: l("Qwen Image 3.0 Pro", "Qwen Image 3.0 Pro"), description: l("La versión Pro de Qwen Image 3", "The Pro version of Qwen Image 3"), href: img("alibaba/qwen-image-3-pro/text-to-image"), icon: Brush },
      { title: l("HY Image 3.5", "HY Image 3.5"), description: l("Hunyuan de Tencent, hasta 4K", "Tencent's Hunyuan, up to 4K"), href: img("tencent/hy-image-3.5-preview/text-to-image"), icon: Palette },
      { title: l("Higgsfield Soul 2.0", "Higgsfield Soul 2.0"), description: l("Moda ultrarrealista de nueva generación", "Next generation ultra-realistic fashion visuals"), href: img("higgsfield-ai/soul/v2/standard"), icon: Sparkles, badge: "TOP" },
      { title: l("Higgsfield Soul Cinema", "Higgsfield Soul Cinema"), description: l("Estética cinematográfica de película", "Cinematic film-grade aesthetic"), href: img("higgsfield-ai/soul/cinema"), icon: Film },
      { title: l("Marketing Studio Sunburst", "Marketing Studio Sunburst"), description: l("Calidad excepcional y ediciones precisas", "Exceptional quality, precise edits"), href: img("marketing-studio/image/sunburst"), icon: Sparkles },
      { title: l("Marketing Studio Flare", "Marketing Studio Flare"), description: l("Imágenes cotidianas impactantes, rápido", "Stunning everyday images, fast"), href: img("marketing-studio/image/flare"), icon: Sparkles },
      { title: l("Grok Imagine 2.0", "Grok Imagine 2.0"), description: l("Genera y edita en alta resolución, de xAI", "High-resolution generation and editing by xAI"), href: img("xai/grok-imagine-image-2.0"), icon: Wand2 },
      { title: l("Qwen Image 3", "Qwen Image 3"), description: l("Edición fiel con hasta 3 referencias", "Faithful editing with up to 3 references"), href: img("alibaba/qwen-image-3/edit"), icon: Brush },
      { title: l("Ideogram 4.0", "Ideogram 4.0"), description: l("El mejor texto dentro de la imagen", "Best-in-class text inside images"), href: img("ideogram/v4.0"), icon: ImagePlus },
      { title: l("Recraft V4.1", "Recraft V4.1"), description: l("Imágenes fotorrealistas y expresivas", "Photorealistic and expressive images"), href: img("recraft/v4.1/text-to-image"), icon: Palette },
      { title: l("Z-Image", "Z-Image"), description: l("Retratos realistas al instante", "Instant lifelike portraits"), href: img("z-image/turbo"), icon: UserRound },
    ],
  },
  {
    key: "video",
    href: "/video",
    cards: [
      { title: l("Crear video", "Create Video"), href: "/video", art: "/art/text-to-video.webp", icon: Video },
      { title: l("Editar video", "Edit Video"), href: "/video?tab=edit&mode=edit", art: "/art/video-edit.webp", icon: Wand2 },
      { title: l("Cinema Studio", "Cinema Studio"), href: "/cinema", art: "/art/use-cases/director-scene.webp", icon: Clapperboard },
      { title: l("Genjutsu", "Genjutsu"), href: "/video?tab=genjutsu", art: "/art/explore/genjutsu.webp", icon: Sparkles },
    ],
    promo: { title: l("Seedance 2.6", "Seedance 2.6"), description: l("Lo nuevo de ByteDance: hasta 30 s en 4K con sonido, desde texto, fotogramas o hasta 50 referencias", "ByteDance's newest: up to 30 s in 4K with sound, from text, frames or up to 50 references"), href: vid("bytedance/seedance-2.6/text-to-video"), icon: AudioLines },
    features: [
      { title: l("Crear video", "Create Video"), description: l("Genera videos con IA", "Generate AI videos"), href: "/video", icon: Video },
      { title: l("Cinema Studio", "Cinema Studio"), description: l("Video cinematográfico con referencias", "Cinematic video from your references"), href: vid("higgsfield/cinema-studio/4.0"), icon: Clapperboard },
      { title: l("Spaces", "Spaces"), description: l("Lienzo de nodos con flujos repetibles", "Node canvas with repeatable workflows"), href: "/spaces", icon: Workflow },
      { title: l("Content Factory", "Content Factory"), description: l("Cortos «¿Qué pasaría si…?» con gráficos y voz", "\"What if...?\" shorts with graphics and a voice"), href: "/factory", icon: Factory, badge: "NEW" },
      { title: l("Editing Room", "Editing Room"), description: l("Cambia la luz, el ángulo, la cámara, el lugar o la persona de un tramo", "Change the light, angle, camera, place or person of any moment"), href: "/editing-room", icon: Scissors, badge: "NEW" },
      { title: l("Editar video", "Edit Video"), description: l("Edita escenas, planos y elementos", "Edit scenes, shots and elements"), href: "/video?tab=edit&mode=edit", icon: Wand2 },
      { title: l("Cambiar estilo", "Restyle"), description: l("Anime, stop motion o 3D con el mismo movimiento", "Anime, stop motion or 3D with the same motion"), href: "/video?tab=genjutsu&mode=restyle", icon: Palette },
      { title: l("Extender video", "Extend Video"), description: l("Continúa el plano donde terminó", "Continue the shot where it ended"), href: "/video?tab=edit&mode=extend", icon: Clock },
      { title: l("Control de movimiento", "Motion Control"), description: l("Tu personaje hace cualquier movimiento", "Your character performs any motion"), href: "/video?tab=motion", icon: Move },
      { title: l("Elementos", "Elements"), description: l("Personajes y productos reutilizables", "Reusable characters and products"), href: "/elements", icon: Boxes },
      { title: l("Reiluminar video", "Video Relight"), description: l("Cambia la luz de un clip", "Change the lighting of a clip"), href: "/presets/video-relight", icon: SunMedium },
      { title: l("Etalonar video", "Change Color Palette"), description: l("Otra paleta y otro ambiente para tu clip", "A new palette and mood for your clip"), href: "/presets/video-color-grade", icon: Palette },
      { title: l("Multiplicador de anuncios", "Ad Multiplier"), description: l("Cambia el producto de un anuncio", "Swap the product in an ad"), href: "/presets/ad-multiplier", icon: Megaphone },
      { title: l("Casos de uso", "Use cases"), description: l("Recetas listas por objetivo", "Ready-made recipes by goal"), href: "/use-cases", icon: Layers },
    ],
    models: [
      { title: l("Seedance 2.5", "Seedance 2.5"), description: l("Videos cinematográficos de hasta 30 segundos", "Cinematic videos up to 30 seconds"), href: vid("bytedance/seedance-2.5/text-to-video"), icon: AudioLines, badge: "TOP" },
      { title: l("Seedance 2.6", "Seedance 2.6"), description: l("El Seedance más nuevo: hasta 30 s y 4K, con 50 referencias, edición y extensión", "The newest Seedance: up to 30 s and 4K, with 50 references, editing and extending"), href: vid("bytedance/seedance-2.6/text-to-video"), icon: AudioLines, badge: "NEW" },
      { title: l("FLUX 3.1 Video", "FLUX 3.1 Video"), description: l("Video con sonido de Black Forest Labs, de 5 a 20 s y hasta 4K", "Black Forest Labs' video with sound, 5 to 20 s and up to 4K"), href: vid("black-forest-labs/flux-3.1/text-to-video"), icon: Film, badge: "NEW" },
      { title: l("Kling 4.5 Preview", "Kling 4.5 Preview"), description: l("Hasta 45 s a 1080p, o un borrador a 480p desde 0,049 USD/s", "Up to 45 s at 1080p, or a 480p draft from $0.049/s"), href: vid("kling-video/v4.5-preview/text-to-video"), icon: Sparkles },
      { title: l("Muse Video 2", "Muse Video 2"), description: l("De Meta: hasta 30 s con sonido, desde texto, una imagen, referencias o un video", "From Meta: up to 30 s with sound, from text, an image, references or a video"), href: vid("meta/muse-video-2/text-to-video"), icon: Sparkles },
      { title: l("PixVerse V7", "PixVerse V7"), description: l("Hasta 60 s a 2K con audio, desde texto, una imagen o referencias", "Up to 60 s at 2K with audio, from text, an image or references"), href: vid("pixverse/v7/text-to-video"), icon: Sparkles },
      { title: l("HappyWan", "HappyWan"), description: l("Hasta 45 s desde texto, fotogramas, referencias o un video (Prime: más rápido)", "Up to 45 s from text, frames, references or a video (Prime: faster)"), href: vid("alibaba/happy-wan/text-to-video"), icon: Sparkles },
      { title: l("MAGI-2", "MAGI-2"), description: l("Video 1080p con sonido de 4 a 30 s, desde texto, fotogramas o referencias", "1080p video with sound, 4 to 30 s, from text, frames or references"), href: vid("sand/magi-2/text-to-video"), icon: Film },
      { title: l("Seedance 2.5 Flash", "Seedance 2.5 Flash"), description: l("Seedance 2.5 rápido y barato, hasta 30 s a 720p", "Fast, cheaper Seedance 2.5, up to 30 s at 720p"), href: vid("bytedance/seedance-2.5-flash/text-to-video"), icon: AudioLines },
      { title: l("Higgsfield Genjutsu", "Higgsfield Genjutsu"), description: l("Transfiere movimiento, cambia objetos o el estilo de un video (también en Light, más barato)", "Transfer motion, swap objects or restyle a video (also Light, cheaper)"), href: "/video?tab=genjutsu", icon: Sparkles },
      { title: l("Kling 4.0", "Kling 4.0"), description: l("Escenas de hasta 30 s con referencias y edición, ahora en 4K y HDR", "Up to 30s scenes with references and editing, now in 4K and HDR"), href: vid("kling-video/v4.0/text-to-video"), icon: Film },
      { title: l("Kling 4.0 Flash", "Kling 4.0 Flash"), description: l("Kling 4.0 más rápido y barato, de 3 a 20 s", "Faster, cheaper Kling 4.0, 3 to 20 s"), href: vid("kling-video/v4.0-flash/text-to-video"), icon: Film },
      { title: l("Kling 3.0", "Kling 3.0"), description: l("Videos cinematográficos con audio", "Cinematic videos with audio"), href: vid("kling-video/v3.0/pro/text-to-video"), icon: Film },
      { title: l("Kling Motion Control", "Kling Motion Control"), description: l("Transfiere el movimiento de un video a una imagen", "Transfer motion from video to image"), href: "/video?tab=motion", icon: Move },
      { title: l("Kling O3 Edit", "Kling O3 Edit"), description: l("Edita videos con texto", "Edit videos with text prompts"), href: vid("kling-video/o3/video-edit"), icon: Wand2 },
      { title: l("MiniMax H3 Lite", "MiniMax H3 Lite"), description: l("MiniMax H3 barato a 480p o 768p, de 4 a 15 s", "Cheap MiniMax H3 at 480p or 768p, 4 to 15 s"), href: vid("minimax/h3-lite/text-to-video"), icon: Waves },
      { title: l("MiniMax H3 Highspeed", "MiniMax H3 Highspeed"), description: l("MiniMax H3 rápido a 480p o 768p", "Fast MiniMax H3 at 480p or 768p"), href: vid("minimax/h3-highspeed/text-to-video"), icon: Waves },
      { title: l("MiniMax H3", "MiniMax H3"), description: l("Videos 2K desde texto, fotogramas o referencias", "2K videos from text, keyframes or references"), href: vid("minimax/h3/text-to-video"), icon: Waves },
      { title: l("Wan 3.0", "Wan 3.0"), description: l("Desde texto, fotogramas o referencias multimodales", "From text, keyframes or multimodal references"), href: vid("alibaba/wan-3.0/text-to-video"), icon: Waves },
      { title: l("Grok Imagine 1.5", "Grok Imagine 1.5"), description: l("Video cinematográfico con audio sincronizado", "Cinematic video with synchronized audio"), href: vid("xai/grok-imagine-video/v1.5/reference-to-video"), icon: Wand2 },
      { title: l("HappyHorse 1.1", "HappyHorse 1.1"), description: l("El modelo de video y audio n.º 1 de Alibaba", "Alibaba's #1 ranked video and audio model"), href: vid("alibaba/happy-horse/v1.1/text-to-video"), icon: Sparkles },
      { title: l("Seedance 2.0", "Seedance 2.0"), description: l("Texto, imagen y referencias a video", "Text, image and references to video"), href: vid("bytedance/seedance-2.0/text-to-video"), icon: AudioLines },
      { title: l("MiniMax Hailuo 2.3", "MiniMax Hailuo 2.3"), description: l("Video muy dinámico y rápido", "Fastest high-dynamic video"), href: vid("minimax/hailuo-2.3/standard/text-to-video"), icon: Waves },
      { title: l("LTX-2.5", "LTX-2.5"), description: l("Rápido y barato para iterar", "Fast and cheap to iterate"), href: vid("lightricks/ltx-2.5/text-to-video/fast"), icon: Film },
      { title: l("LTX 2.5 audio a video", "LTX 2.5 Audio to Video"), description: l("Un video sincronizado con tu voz o tu música", "A video synced to your voice or music"), href: vid("lightricks/ltx-2.5/audio-to-video/fast"), icon: AudioLines },
      { title: l("PixVerse V6", "PixVerse V6"), description: l("Efectos y estilos para redes", "Effects and styles for social"), href: vid("pixverse/v6/text-to-video"), icon: Film },
      { title: l("PixVerse V6 Max", "PixVerse V6 Max"), description: l("La versión de más calidad de PixVerse V6, hasta 1080p", "The higher-quality PixVerse V6, up to 1080p"), href: vid("pixverse/v6-max/text-to-video"), icon: Film },
      { title: l("APIMart Zoe", "APIMart Zoe"), description: l("Video de hasta 4K desde texto, imágenes o referencias", "Up to 4K video from text, images or references"), href: vid("apimart/zoe/text-to-video"), icon: Film },
    ],
  },
  {
    key: "audio",
    href: "/audio",
    cards: [
      { title: l("Texto a voz", "Text to Speech"), href: "/audio?tab=text-to-speech", icon: Mic },
      { title: l("Cambio de voz", "Voice Change"), href: "/voice", art: "/art/use-cases/voice-swap.svg", icon: AudioLines },
      { title: l("Música", "Music"), href: "/audio?tab=music", art: "/art/use-cases/soundtrack.svg", icon: Music },
    ],
    promo: { title: l("Eleven v4", "Eleven v4"), description: l("Narración expresiva con control de estabilidad", "Expressive narration with stability controls"), href: "/audio?tab=text-to-speech&model=eleven_v4", icon: AudioLines },
    features: [
      { title: l("Texto a voz", "Text to Speech"), description: l("Genera voz a partir de texto", "Generate speech from text"), href: "/audio?tab=text-to-speech", icon: Mic },
      { title: l("Cambio de voz", "Voice Change"), description: l("Cambia la voz de cualquier video", "Swap voices in any video"), href: "/voice", icon: AudioLines },
      { title: l("Efectos de sonido", "Sound Effects"), description: l("Cualquier sonido descrito con palabras", "Any sound described in words"), href: "/audio?tab=sound-effects", icon: Volume2 },
      { title: l("Música", "Music"), description: l("Pistas originales a partir de un prompt", "Original tracks from a prompt"), href: "/audio?tab=music", icon: Music },
      { title: l("Aislar voz", "Voice Isolator"), description: l("Limpia la voz de ruido y música", "Clean speech from noise and music"), href: "/audio?tab=voice-isolator", icon: Waves },
      { title: l("Voces", "Voices"), description: l("Gratis en español, tu cuenta y crear voces", "Free Spanish voices, your account and voice creation"), href: "/voices", icon: Users },
      { title: l("Sonoteca", "Sound library"), description: l("Tus sonidos ordenados y reutilizables", "Your sounds, sorted and reusable"), href: "/sounds", icon: Layers },
    ],
    models: [
      { title: l("Eleven v4", "Eleven v4"), description: l("Narración expresiva con control de estabilidad", "Expressive narration with stability controls"), href: "/audio?tab=text-to-speech&model=eleven_v4", icon: AudioLines },
      { title: l("Eleven v4 Turbo", "Eleven v4 Turbo"), description: l("Voz expresiva y rápida", "Fast expressive speech"), href: "/audio?tab=text-to-speech&model=eleven_v4_turbo", icon: AudioLines },
      { title: l("Eleven v3", "Eleven v3"), description: l("Emoción y entonación con etiquetas", "Emotion and delivery control via inline tags"), href: "/audio?tab=text-to-speech&model=eleven_v3", icon: AudioLines },
      { title: l("Eleven Music", "Eleven Music"), description: l("Música con o sin letra", "Music with or without lyrics"), href: "/audio?tab=music", icon: Music },
      { title: l("Eleven Sound Effects", "Eleven Sound Effects"), description: l("Efectos y ambientes en bucle", "Effects and loopable ambiences"), href: "/audio?tab=sound-effects", icon: Volume2 },
    ],
  },
  {
    key: "agentic",
    href: "/supercomputer",
    titles: [l("Para agentes", "For agents"), l("Recursos", "Resources")],
    cards: [
      { title: l("Supercomputer", "Supercomputer"), href: "/supercomputer", icon: Bot },
      { title: l("Katana", "Katana"), href: "/katana", art: "/art/presets/morph.webp", icon: Swords },
      { title: l("Content Factory", "Content Factory"), href: "/factory", art: "/factory/neon-grid.jpg", icon: Factory },
      { title: l("Spaces", "Spaces"), href: "/spaces", icon: Workflow },
    ],
    promo: { title: l("Supercomputer", "Supercomputer"), description: l("Un agente que elige modelos y te propone; generas con un clic", "An agent that picks models and proposes; you generate with one click"), href: "/supercomputer", icon: Bot },
    features: [
      { title: l("Skills", "Skills"), description: l("Recetas que el agente sigue con /nombre", "Recipes the agent follows with /name"), href: "/skills", icon: Sparkles },
      { title: l("MCP", "MCP"), description: l("Claude Code y Codex generan por ti", "Claude Code and Codex create for you"), href: "/mcp", icon: Bot },
      { title: l("Elementos", "Elements"), description: l("Personajes y productos reutilizables", "Reusable characters and products"), href: "/elements", icon: Boxes },
    ],
    models: [
      { title: l("Casos de uso", "Use cases"), description: l("Recetas listas por objetivo", "Ready-made recipes by goal"), href: "/use-cases", icon: BookOpen },
      { title: l("Presets", "Presets"), description: l("Recetas guardadas con su entrada", "Saved recipes with their input"), href: "/presets", icon: Layers },
      { title: l("Apps", "Apps"), description: l("Efectos de un clic", "One-click effects"), href: "/presets?c=Apps", icon: Wand2 },
    ],
  },
  {
    key: "studios",
    href: "/cinema",
    cards: [
      { title: l("Cinema Studio", "Cinema Studio"), href: "/cinema", art: "/art/use-cases/director-scene.webp", icon: Clapperboard },
      { title: l("Ads Studio", "Ads Studio"), href: "/image?tab=create&mode=ads", art: "/art/presets/hero-shot.webp", icon: Megaphone },
      { title: l("Content Factory", "Content Factory"), href: "/factory", art: "/factory/neon-grid.jpg", icon: Factory },
      { title: l("AI Influencer", "AI Influencer"), href: "/influencer", art: "/art/presets/ai-influencer.webp", icon: UserRound },
      { title: l("Genjutsu", "Genjutsu"), href: "/video?tab=genjutsu", art: "/art/explore/genjutsu.webp", icon: Sparkles },
      { title: l("Katana", "Katana"), href: "/katana", art: "/art/presets/morph.webp", icon: Swords },
      { title: l("Editing Room", "Editing Room"), href: "/editing-room", art: "/art/editing-room.webp", icon: Scissors },
    ],
    promo: { title: l("Casos de uso", "Use cases"), description: l("Recetas paso a paso para cada estudio", "Step-by-step recipes for every studio"), href: "/use-cases", icon: BookOpen },
    features: [],
    models: [],
  },
];
