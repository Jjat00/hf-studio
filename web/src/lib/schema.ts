import type { JSONSchema } from "./types";

/** Tipos de control con los que se pinta cada campo del input_schema de un modelo. */
export type Field =
  | { kind: "prompt"; key: string; schema: JSONSchema; required: boolean }
  | { kind: "media"; key: string; schema: JSONSchema; required: boolean; media: "image" | "video" | "audio"; multiple: boolean; max: number; label: string; hint: string }
  | { kind: "enum"; key: string; schema: JSONSchema; required: boolean; options: (string | number)[] }
  | { kind: "range"; key: string; schema: JSONSchema; required: boolean; min: number; max: number; integer: boolean }
  | { kind: "number"; key: string; schema: JSONSchema; required: boolean; integer: boolean }
  | { kind: "toggle"; key: string; schema: JSONSchema; required: boolean }
  | { kind: "text"; key: string; schema: JSONSchema; required: boolean; multiline: boolean }
  | { kind: "json"; key: string; schema: JSONSchema; required: boolean }
  | { kind: "elements"; key: string; schema: JSONSchema; required: boolean }
  | { kind: "style"; key: string; schema: JSONSchema; required: boolean };

/** Orden en que aparecen los ajustes, imitando a Higgsfield: calidad, duración, formato, audio. */
const ORDER = ["mode", "resolution", "quality", "duration", "aspect_ratio", "generate_audio", "sound", "seed"];

function typeOf(s: JSONSchema): string | undefined {
  return Array.isArray(s.type) ? s.type.find((t) => t !== "null") : s.type;
}

function mediaKind(key: string): "image" | "video" | "audio" | null {
  if (!/(_url|_urls)$/.test(key) && key !== "input_images") return null;
  if (key.startsWith("video")) return "video";
  if (key.startsWith("audio")) return "audio";
  if (/image|frame/.test(key)) return "image";
  return null;
}

export function requiredKeys(schema: JSONSchema): Set<string> {
  return new Set(schema.required ?? []);
}

/** Modelos cuyo campo `elements` acepta elementos de HF Studio (APIMart y KIE); en los demás, ids de Higgsfield. */
export function takesStudioElements(modelId: string) {
  return modelId.startsWith("kling-video/v3.0/");
}

/** Modelos que eligen un estilo por id (`preset_id`) de un catálogo que publica Higgsfield (GET /v1/model-styles). */
const STYLE_MODELS = new Set(["higgsfield/genjutsu/restyle/v1.0"]);
export const hasStyles = (modelId: string) => STYLE_MODELS.has(modelId);

export function fieldsFor(schema: JSONSchema, modelId = ""): Field[] {
  const props = schema.properties ?? {};
  const req = requiredKeys(schema);
  const fields: Field[] = [];
  for (const [key, s] of Object.entries(props)) {
    const required = req.has(key);
    const type = typeOf(s);
    const media = mediaKind(key);
    if (key === "elements" && type === "array" && takesStudioElements(modelId)) {
      // Kling 3.0: elementos de HF Studio (selector propio) en vez de ids de Higgsfield escritos a mano.
      fields.push({ kind: "elements", key, schema: s, required });
    } else if (key === "preset_id" && hasStyles(modelId)) {
      fields.push({ kind: "style", key, schema: s, required });
    } else if (key === "prompt" && type === "string") {
      fields.push({ kind: "prompt", key, schema: s, required });
    } else if (media) {
      const multiple = type === "array";
      // Etiqueta genérica; la UI la sustituye por la traducida si conoce el campo.
      const [label, hint] = [s.title ?? key, ""];
      fields.push({ kind: "media", key, schema: s, required, media, multiple, max: multiple ? (s.maxItems ?? 4) : 1, label, hint });
    } else if (s.enum) {
      fields.push({ kind: "enum", key, schema: s, required, options: s.enum });
    } else if ((type === "integer" || type === "number") && s.minimum !== undefined && s.maximum !== undefined) {
      fields.push({ kind: "range", key, schema: s, required, min: s.minimum, max: s.maximum, integer: type === "integer" });
    } else if (type === "integer" || type === "number") {
      fields.push({ kind: "number", key, schema: s, required, integer: type === "integer" });
    } else if (type === "boolean") {
      fields.push({ kind: "toggle", key, schema: s, required });
    } else if (type === "string") {
      fields.push({ kind: "text", key, schema: s, required, multiline: /prompt|description|text/.test(key) });
    } else {
      fields.push({ kind: "json", key, schema: s, required });
    }
  }
  const rank = (f: Field) => {
    const i = ORDER.indexOf(f.key);
    return i === -1 ? ORDER.length : i;
  };
  return fields.sort((a, b) => rank(a) - rank(b));
}

/** Valores iniciales: los `default` del esquema. */
export function defaultsFor(schema: JSONSchema): Record<string, unknown> {
  const values: Record<string, unknown> = {};
  for (const [key, s] of Object.entries(schema.properties ?? {})) {
    if (s.default !== undefined) values[key] = s.default;
  }
  return values;
}

/** Quita vacíos antes de enviar: el backend valida contra el esquema completo. */
export function cleanInput(values: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(values)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v) && v.length === 0) continue;
    out[k] = v;
  }
  return out;
}

/**
 * Quita los valores que siguen en el `default` del esquema y que el usuario no tocó en este formulario.
 * El servidor los vuelve a poner (`with_defaults`), así que Higgsfield recibe lo mismo; pero enviarlos los
 * marca como elegidos y excluye a los proveedores que no los reproducen (Seedance 2.5 con
 * `bitrate_mode=high` quedaba solo en Higgsfield al doble de precio).
 */
export function withoutUntouchedDefaults(
  values: Record<string, unknown>,
  schema: JSONSchema,
  touched: ReadonlySet<string>,
): Record<string, unknown> {
  const props = schema.properties ?? {};
  // Los obligatorios se envían siempre: la API valida la entrada antes de completar los defaults.
  const required = new Set(schema.required ?? []);
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(values)) {
    const d = props[k]?.default;
    if (!touched.has(k) && !required.has(k) && d !== undefined && JSON.stringify(d) === JSON.stringify(v)) continue;
    out[k] = v;
  }
  return out;
}

/** Nombre legible de un campo: el traducido si existe, si no la clave en formato de frase. */
export function humanize(key: string, names: Record<string, string>) {
  return names[key] ?? key.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}
