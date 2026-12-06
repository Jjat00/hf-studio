import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { I18nProvider } from "@/components/i18n";
import { REPO } from "@/lib/dict";
import { SITE } from "@/lib/site";
import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin"], axes: ["opsz"] });
const mono = JetBrains_Mono({ variable: "--font-jetbrains", subsets: ["latin"], weight: ["400", "500"] });

const title = "HF Studio · Todos los modelos de IA al precio más bajo, open source";
const description =
  "Estudio de IA open source: 329 modelos de video, imagen y 3D (Nano Banana, GPT Image, Veo 3.1, Seedance, Kling, Ideogram 4.6…) por el proveedor más barato (Higgsfield, APIMart, KIE o fal.ai), voz, música y efectos con ElevenLabs, y un servidor MCP para Claude Code y Codex. Ves la cotización en USD antes de generar y pagas solo lo que usas.";

export const metadata: Metadata = {
  metadataBase: new URL(SITE),
  title,
  description,
  // Guía para agentes de IA: cómo instalar HF Studio y conectarlo por MCP.
  alternates: { types: { "text/markdown": "/llms.txt" } },
  openGraph: { title, description, type: "website", images: ["/og.jpg"] },
  twitter: { card: "summary_large_image", title, description, images: ["/og.jpg"] },
};

const jsonLd = {
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  name: "HF Studio",
  description,
  url: SITE,
  applicationCategory: "MultimediaApplication",
  operatingSystem: "Windows, macOS, Linux",
  license: "https://opensource.org/licenses/MIT",
  isAccessibleForFree: true,
  offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
  codeRepository: REPO,
  softwareHelp: `${REPO}/blob/main/AGENTS.md`,
};

export const viewport: Viewport = { themeColor: "#0a0a0b" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es" className={`${inter.variable} ${mono.variable}`}>
      <body style={{ fontOpticalSizing: "auto" }}>
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}
