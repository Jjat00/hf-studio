"use client";

import { Box } from "lucide-react";
import { useEffect, useState, type CSSProperties } from "react";
import { outputSrc } from "@/lib/studio";
import type { Output } from "@/lib/types";

// <model-viewer> (Google, Apache-2.0) es un elemento HTML propio: se registra al importarse, solo en el navegador.
declare module "react" {
  // eslint-disable-next-line @typescript-eslint/no-namespace
  namespace JSX {
    interface IntrinsicElements {
      "model-viewer": React.DetailedHTMLProps<React.HTMLAttributes<HTMLElement>, HTMLElement> & {
        src?: string;
        poster?: string;
        alt?: string;
        "camera-controls"?: string;
        "auto-rotate"?: string;
        "shadow-intensity"?: string;
        exposure?: string;
        loading?: string;
      };
    }
  }
}

let loader: Promise<unknown> | null = null;

function useModelViewer() {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    loader ??= import("@google/model-viewer");
    let alive = true;
    loader.then(() => alive && setReady(true)).catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);
  return ready;
}

/** Visor interactivo de un modelo 3D (GLB): se gira con el ratón o el dedo y rota solo mientras no se toca. */
export function ModelViewer({ out, poster, alt, className, style }: { out: Output; poster?: Output; alt?: string; className?: string; style?: CSSProperties }) {
  const ready = useModelViewer();
  const src = outputSrc(out);
  const isGlb = /\.(glb|gltf)(\?|$)/i.test(src) || (out.content_type ?? "").startsWith("model/gltf");
  if (!isGlb) {
    // FBX u OBJ: el navegador no los muestra; se ofrecen para descargar.
    return <ModelTile poster={poster} alt={alt} className={className} style={style} />;
  }
  return (
    <div className={className} style={style} onClick={(e) => e.stopPropagation()}>
      {ready ? (
        <model-viewer
          src={src}
          poster={poster ? outputSrc(poster) : undefined}
          alt={alt}
          camera-controls=""
          auto-rotate=""
          shadow-intensity="1"
          exposure="1"
          style={{ width: "100%", height: "100%", background: "transparent" }}
        />
      ) : (
        <ModelTile poster={poster} alt={alt} className="size-full" />
      )}
    </div>
  );
}

/** Miniatura estática de un modelo 3D para las rejillas: su vista previa si la hay, o un icono. Un visor por
 * tarjeta agotaría los contextos WebGL del navegador. */
export function ModelTile({ poster, alt, className, style }: { poster?: Output; alt?: string; className?: string; style?: CSSProperties }) {
  return (
    <div className={`relative flex items-center justify-center bg-surface-3 ${className ?? ""}`} style={style}>
      {poster ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={outputSrc(poster)} alt={alt ?? ""} className="block size-full object-contain" loading="lazy" />
      ) : (
        <Box className="size-12 text-fg-3" strokeWidth={1.25} />
      )}
      <span className="pointer-events-none absolute bottom-3 left-3 rounded-full bg-black/60 px-2 py-0.5 text-[11px] font-semibold tracking-wide text-white">3D</span>
    </div>
  );
}

/** Vista previa que acompaña a la malla en los resultados de una generación 3D. */
export function previewOf(outputs: Output[]): Output | undefined {
  return outputs.find((o) => o.preview);
}
