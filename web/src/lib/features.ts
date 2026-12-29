import { l, type L } from "./i18n";

/** Accesos de la portada (Explore), en el orden de la de Higgsfield. */
export type Feature = {
  title: L;
  description: L;
  href: string;
  kind: "Video" | "Image" | "3D" | "Agents";
  badge?: "TOP" | "NEW";
  icon: "bars" | "frames" | "layers" | "wand" | "clock" | "swap" | "move" | "sparkles" | "brush" | "terminal" | "user" | "workflow" | "clapper" | "box";
  art: string;
  /** Video en bucle en lugar de la imagen (la imagen hace de póster). */
  video?: string;
};

/** Fila superior: tres tarjetas grandes con pie en mayúsculas. */
export const BANNERS: Feature[] = [
  { title: l("Seedance 2.5", "Seedance 2.5"), description: l("Videos de hasta 30 segundos desde texto, imagen, video o audio", "Up to 30-second videos from text, image, video or audio"), href: "/video?model=bytedance/seedance-2.5/text-to-video", kind: "Video", badge: "TOP", icon: "bars", art: "/art/explore/seedance.jpg", video: "/art/explore/seedance.mp4" },
  { title: l("Higgsfield Genjutsu", "Higgsfield Genjutsu"), description: l("Subes un video. Salen versiones sin fin", "One upload in. Endless new versions out"), href: "/video?tab=genjutsu", kind: "Video", icon: "swap", art: "/art/explore/genjutsu.webp" },
  { title: l("AI Influencer", "AI Influencer"), description: l("Elige el look, añade movimiento y publica", "Pick the look, add motion and post"), href: "/influencer", kind: "Image", badge: "NEW", icon: "user", art: "/art/explore/influencer.webp" },
];

/** Rejilla junto a la promo: accesos compactos. */
export const TILES: Feature[] = [
  { title: l("Seedance 2.5", "Seedance 2.5"), description: l("El modelo de video más avanzado", "The most advanced video model"), href: "/video?model=bytedance/seedance-2.5/text-to-video", kind: "Video", badge: "TOP", icon: "bars", art: "" },
  { title: l("Editing Room", "Editing Room"), description: l("Cambia la luz, el ángulo o la persona de cualquier momento", "Change the light, angle or person of any moment"), href: "/editing-room", kind: "Video", badge: "NEW", icon: "wand", art: "" },
  { title: l("Kling 4.5 Preview", "Kling 4.5 Preview"), description: l("Hasta 45 s y 9 referencias, con borrador a 480p desde 0,049 USD/s", "Up to 45 s and 9 references, with 480p drafts from $0.049/s"), href: "/video?model=kling-video/v4.5-preview/text-to-video", kind: "Video", icon: "frames", art: "" },
  { title: l("Crear 3D", "Create 3D"), description: l("Tripo, Hunyuan3D, Meshy y Trellis: de una foto o un texto a un GLB", "Tripo, Hunyuan3D, Meshy and Trellis: from a photo or a text to a GLB"), href: "/3d", kind: "3D", badge: "NEW", icon: "box", art: "" },
  { title: l("H3 Max en bucle", "H3 Max Loop"), description: l("Videos que se repiten sin corte, desde un texto o una imagen, desde 0,05 USD/s", "Videos that repeat with no visible cut, from a text or an image, from $0.05/s"), href: "/video?model=minimax/h3-max-loop/text-to-video", kind: "Video", badge: "NEW", icon: "clock", art: "" },
  { title: l("ImagineArt 2.0", "ImagineArt 2.0"), description: l("El modelo de imagen de ImagineArt, desde 0,045 USD", "ImagineArt's image model, from $0.045"), href: "/image?model=imagineart/imagineart-2.0/text-to-image", kind: "Image", badge: "NEW", icon: "sparkles", art: "" },
  { title: l("MCP para agentes", "MCP for Agents"), description: l("Claude Code y Codex crean por ti", "Claude Code and Codex create for you"), href: "/mcp", kind: "Agents", icon: "terminal", art: "" },
];

/** Apps de un clic (presets de serie de la categoría Apps). */
export const APPS: Feature[] = [
  { title: l("Reiluminar", "Relight"), description: l("Otra luz, mismo sujeto", "New light, same subject"), href: "/presets/relight", kind: "Image", icon: "sparkles", art: "/art/presets/relight.webp" },
  { title: l("Cambio de cara", "Face Swap"), description: l("Una cara en otra foto", "A face in another photo"), href: "/presets/face-swap", kind: "Image", icon: "user", art: "/art/presets/face-swap.webp" },
  { title: l("Cambio de personaje", "Character Swap"), description: l("Tu personaje en otra escena", "Your character in another scene"), href: "/presets/character-swap", kind: "Image", icon: "swap", art: "/art/presets/character-swap.webp" },
  { title: l("Cambiar paleta", "Color Palette"), description: l("Otro ambiente de color", "A new color mood"), href: "/presets/color-palette", kind: "Image", icon: "brush", art: "/art/presets/color-palette.webp" },
  { title: l("Reencuadrar", "Reframe"), description: l("Cualquier formato", "Any aspect ratio"), href: "/presets/reframe-image", kind: "Image", icon: "frames", art: "/art/presets/reframe-image.webp" },
  { title: l("Reiluminar video", "Video Relight"), description: l("La luz de un clip", "Relight a clip"), href: "/presets/video-relight", kind: "Video", icon: "sparkles", art: "/art/presets/video-relight.webp" },
  { title: l("Etalonar video", "Video Color Grade"), description: l("Otra paleta para tu clip", "A new palette for your clip"), href: "/presets/video-color-grade", kind: "Video", icon: "brush", art: "/art/presets/video-color-grade.webp" },
  { title: l("Multiplicador de anuncios", "Ad Multiplier"), description: l("Tu producto en cualquier anuncio", "Your product in any ad"), href: "/presets/ad-multiplier", kind: "Video", icon: "layers", art: "/art/presets/ad-multiplier.webp" },
];
