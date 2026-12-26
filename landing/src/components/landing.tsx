"use client";

import clsx from "clsx";
import { ArrowRight, AtSign, BookOpen, Bot, Box, Check, Clapperboard, Cloud, Coins, Copy, Film, Globe, Image as ImageIcon, Layers, Library, Repeat, Scissors, Shapes, ShieldCheck, Sparkles, Star, Terminal, User, Wand2, Zap } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { REPO, AUTHOR } from "@/lib/dict";
import { SITE } from "@/lib/site";
import { useI18n } from "./i18n";
import { Logo } from "./logo";
import { AudioPlayer, BeforeAfter, LoopVideo, SfxPad, VoiceCompare } from "./media";

const M = "/media";

function GitHubMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden className={className}>
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
    </svg>
  );
}

function Kicker({ children }: { children: React.ReactNode }) {
  return <p className="font-mono text-[12px] tracking-[0.08em] text-fg-3 uppercase">{children}</p>;
}

const WRAP = "mx-auto w-full max-w-[1440px] px-5 md:px-10 xl:px-14";

function Nav() {
  const { t, locale, setLocale } = useI18n();
  const links = [
    ["#novedades", t.nav.news],
    ["#modelos", t.nav.models],
    ["#3d", t.nav.threeD],
    ["#spaces", t.nav.spaces],
    ["#audio", t.nav.audio],
    ["#agentes", t.nav.agents],
    ["#empezar", t.nav.start],
    [`${REPO}#readme`, t.nav.docs],
  ];
  return (
    <header className="absolute inset-x-0 top-0 z-40">
      <nav className={clsx(WRAP, "flex h-[72px] items-center gap-6 xl:gap-10")}>
        <a href="#" className="flex items-center gap-2.5">
          <Logo size={26} />
          <span className="text-[19px] font-[650] tracking-[-0.02em]">HF Studio</span>
        </a>
        <div className="hidden items-center gap-4 whitespace-nowrap lg:flex xl:gap-7">
          {links.map(([href, label]) => (
            <a key={href} href={href} className="text-sm font-medium text-fg-2 transition-colors hover:text-fg">
              {label}
            </a>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-2">
          <button
            type="button"
            onClick={() => setLocale(locale === "es" ? "en" : "es")}
            className="flex items-center gap-1.5 rounded-md px-2.5 py-2 font-mono text-[13px] text-fg-3 hover:text-fg"
            aria-label="Language"
          >
            <Globe className="size-4" /> {locale === "es" ? "ES" : "EN"}
          </button>
          <a href={REPO} className="flex h-[38px] items-center gap-2 rounded-md bg-white px-4 text-sm font-semibold text-ink transition-colors hover:bg-[#e7e7e7]">
            <Star className="size-4" />
            <span className="hidden sm:inline">{t.nav.star}</span>
            <span className="sm:hidden">GitHub</span>
          </a>
        </div>
      </nav>
    </header>
  );
}

const BTN = "inline-flex h-11 items-center gap-2 rounded-md px-[22px] text-sm font-semibold transition-colors";
const BTN_W = clsx(BTN, "bg-white text-ink hover:bg-[#e7e7e7]");
const BTN_D = clsx(BTN, "border border-white/[0.06] bg-white/[0.08] text-fg backdrop-blur-md hover:bg-white/[0.14]");

function Hero() {
  const { t } = useI18n();
  return (
    <section className="relative overflow-hidden md:h-[min(100svh,960px)] md:min-h-[820px]">
      <video
        src={`${M}/hero.mp4`}
        poster={`${M}/hero.jpg`}
        autoPlay
        muted
        loop
        playsInline
        aria-hidden
        className="absolute inset-0 size-full object-cover object-[70%_50%]"
      />
      <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(10,10,11,.96)_0%,rgba(10,10,11,.82)_32%,rgba(10,10,11,.2)_62%,rgba(10,10,11,0)_100%)] max-md:bg-[linear-gradient(0deg,rgba(10,10,11,.95)_10%,rgba(10,10,11,.55)_60%,rgba(10,10,11,.35)_100%)]" />
      <div className="absolute inset-0 bg-[linear-gradient(0deg,var(--color-page)_0%,rgba(10,10,11,0)_28%)]" />
      <div className={clsx(WRAP, "relative flex h-full flex-col pt-[260px] pb-20 md:justify-center md:pt-28 md:pb-10")}>
        <p className="mb-5 flex items-center gap-2.5 text-[15px] font-semibold md:text-[17px]">
          <Star className="size-5" /> {t.hero.eyebrow}
        </p>
        <h1 className="headline text-[48px] sm:text-[68px] lg:text-[clamp(64px,6.6vw,104px)]">
          {t.hero.title1}
          <span className="mt-1.5 block tracking-[-0.035em] text-lime uppercase">{t.hero.title2}</span>
        </h1>
        <p className="mt-7 max-w-[540px] text-[17px] leading-[1.55] text-fg-2 md:text-[18px]">{t.hero.body}</p>
        <div className="mt-9 flex flex-wrap gap-3">
          <a href="#empezar" className={BTN_W}>
            <Zap className="size-4" /> {t.hero.ctaInstall}
          </a>
          <a href="#modelos" className={BTN_D}>
            {t.hero.ctaModels} <ArrowRight className="size-4" />
          </a>
          <a href="#3d" className={BTN_D}>
            <Box className="size-4" /> {t.hero.cta3d}
          </a>
        </div>
        <AgentPrompt />
      </div>
      <p className="absolute right-5 bottom-5 hidden items-center gap-2 text-[12.5px] font-medium text-fg-2 md:right-10 md:flex xl:right-14">
        <i className="inline-block size-1.5 rounded-full bg-white" />
        <b className="font-semibold text-fg">Seedance 2.5 Draft</b> · {t.hero.credit}
      </p>
    </section>
  );
}

/** Prompt para que el agente del visitante instale HF Studio siguiendo llms.txt. */
function AgentPrompt({ title, className }: { title?: string; className?: string }) {
  const { t } = useI18n();
  const llms = `${SITE}/llms.txt`;
  const text = t.hero.agentPrompt.replace("{llms}", llms);
  const [head, tail] = t.hero.agentPrompt.split("{llms}");
  return (
    <div className={clsx("w-full rounded-xl border border-white/10", className ?? "mt-8 max-w-[600px] bg-black/55 backdrop-blur-xl")}>
      <div className="flex items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
        <p className="flex min-w-0 items-center gap-2 text-[14px] font-semibold">
          <Terminal className="size-4 shrink-0 text-lime" />
          <span className="truncate">{title ?? t.hero.agentTitle}</span>
        </p>
        <CopyLine text={text} />
      </div>
      <p className="thin-scrollbar max-h-[132px] overflow-y-auto px-4 py-3 font-mono text-[12.5px] leading-[1.7] text-fg-2">
        {head}
        <a href="/llms.txt" className="text-lime underline-offset-2 hover:underline">
          {llms}
        </a>
        {tail}
      </p>
      <p className="border-t border-white/10 px-4 py-2.5 text-[12.5px] text-fg-3">{t.hero.agentHint}</p>
    </div>
  );
}

function Stats() {
  const { t } = useI18n();
  return (
    <div className="border-y border-line">
      <div className={clsx(WRAP, "grid grid-cols-2 md:grid-cols-4")}>
        {t.stats.map((s, i) => (
          <div key={s.label} className={clsx("border-line py-7", i % 2 === 1 && "border-l pl-6", i >= 2 && "max-md:border-t", i === 2 && "md:border-l md:pl-7", i === 3 && "md:pl-7")}>
            <p className="headline text-[48px] md:text-[64px]">{s.value}</p>
            <p className="mt-1.5 text-[14px] text-fg-3">{s.label}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Precios de la ruta más barata en la caché de HF Studio el 2026-12-26 (APIMart, KIE y Higgsfield).
 * Cada tarjeta muestra una generación real de ese mismo modelo. */
type ModelCard = { name: string; media: { type: "video" | "image"; src: string; position?: string }; price?: string; route: string; fresh?: boolean; desc: { es: string; en: string } };
const MODELS: ModelCard[] = [
  { name: "Seedance 2.5", media: { type: "video", src: "anime" }, price: "$0.2160/s", route: "APIMart", desc: { es: "Cine de ByteDance hasta 4K y 30 segundos, con sonido.", en: "Cinematic video from ByteDance, up to 4K and 30 seconds, with sound." } },
  { name: "Seedance 2.5 Draft", media: { type: "video", src: "draft-lluvia" }, price: "$0.0961/s", route: "APIMart", desc: { es: "La toma a 480p para revisarla antes del render final en 1080p.", en: "The shot at 480p to review it before the final 1080p render." } },
  { name: "Gemini Omni Flash", media: { type: "video", src: "anime-batalla" }, route: "APIMart · KIE", desc: { es: "El video de Google con audio nativo, de 360p a 4K y hasta 6 referencias.", en: "Google's video model with native audio, 360p to 4K and up to 6 references." } },
  { name: "Kling 4.0 Flash", media: { type: "video", src: "kling-flash-autopista", position: "object-[50%_40%]" }, price: "$0.0850/s", route: "KIE", desc: { es: "Kling a 720p a una fracción del precio, con referencias y video de entrada.", en: "Kling at 720p for a fraction of the price, with references and input video." } },
  { name: "Genjutsu Restyle", media: { type: "video", src: "crochet", position: "object-[50%_60%]" }, route: "Higgsfield", desc: { es: "Cambia el estilo de tu video (anime, crochet, 3D) con el mismo movimiento.", en: "Restyle your video (anime, crochet, 3D) with the same motion." } },
  { name: "Kling 4.5 Preview", fresh: true, media: { type: "video", src: "kling45-tejados" }, price: "$0.1970/s", route: "Higgsfield", desc: { es: "De 3 a 45 segundos a 1080p, con un borrador barato a 480p.", en: "3 to 45 seconds at 1080p, with a cheap 480p draft." } },
  { name: "Seedream 5.5", media: { type: "image", src: "seedream-auto", position: "object-[50%_55%]" }, price: "$0.028/img", route: "APIMart", desc: { es: "Imagen de ByteDance a 2K con hasta 10 referencias.", en: "ByteDance's image model at 2K with up to 10 references." } },
  { name: "Nano Banana 2.1", media: { type: "image", src: "nano-cabana" }, price: "$0.012/img", route: "APIMart", desc: { es: "Crea y edita imágenes con una frase, hasta 4K.", en: "Create and edit images with one sentence, up to 4K." } },
];

function Bars() {
  return (
    <span className="inline-flex h-3.5 items-end gap-[2px]" aria-hidden>
      {[6, 14, 10].map((h) => (
        <i key={h} className="w-[3px] rounded-[1px] bg-fg" style={{ height: h }} />
      ))}
    </span>
  );
}

/** Video de tarjeta: se reproduce al pasar el mouse (y a la vista en pantallas táctiles). */
function HoverVideo({ src, className, label }: { src: string; className?: string; label: string }) {
  return (
    <video
      src={`${M}/${src}.mp4`}
      poster={`${M}/${src}.jpg`}
      aria-label={label}
      muted
      loop
      playsInline
      preload="none"
      className={className}
      onMouseEnter={(e) => e.currentTarget.play().catch(() => {})}
      onMouseLeave={(e) => e.currentTarget.pause()}
    />
  );
}

function Models() {
  const { t, locale } = useI18n();
  const m = t.models;
  return (
    <section id="modelos" className={clsx(WRAP, "scroll-mt-6")}>
      <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="headline text-[52px] md:text-[88px]">{m.title}</h2>
          <p className="mt-2.5 max-w-[620px] text-[16px] leading-normal text-fg-2">{m.body}</p>
        </div>
        <a href="#capacidades" className="flex items-center gap-2 text-sm font-medium text-fg-2 hover:text-fg">
          {m.all} <ArrowRight className="size-4" />
        </a>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {MODELS.map((c) => {
          const cls = clsx("size-full object-cover transition-transform duration-[600ms] ease-[cubic-bezier(.2,.7,.2,1)] group-hover:scale-[1.04]", c.media.position);
          return (
            <div key={c.name} className="group overflow-hidden rounded-xl bg-surface-2 transition-colors hover:bg-surface-3">
              <div className="relative aspect-[16/10] overflow-hidden bg-black">
                {c.media.type === "video" ? (
                  <HoverVideo src={c.media.src} label={c.desc[locale]} className={cls} />
                ) : (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={`${M}/${c.media.src}.webp`} alt={c.desc[locale]} loading="lazy" className={cls} />
                )}
                <span className="absolute bottom-3 left-3 flex items-center gap-1.5 rounded-full bg-black/55 px-2.5 py-1 text-[12px] font-semibold backdrop-blur-md">
                  {c.media.type === "video" ? <Film className="size-3.5 opacity-80" /> : <ImageIcon className="size-3.5 opacity-80" />}
                  {c.media.type === "video" ? m.video : m.image}
                </span>
              </div>
              <div className="px-5 pt-5 pb-[22px]">
                <p className="card-title flex items-center gap-2.5 text-[22px]">
                  <Bars /> {c.name}
                  {c.fresh && <span className="rounded border border-lime/20 bg-lime/10 px-1.5 py-0.5 text-[11.5px] font-semibold tracking-normal text-lime">{m.fresh}</span>}
                </p>
                <p className="mt-2.5 min-h-[44px] text-[14.5px] leading-normal text-fg-2">{c.desc[locale]}</p>
                <div className="mt-5 flex items-baseline justify-between gap-3 font-mono text-[13.5px]">
                  <b className="font-medium">{c.price ?? m.quote}</b>
                  <span className="text-[11.5px] text-fg-3">{c.route}</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

/** Líneas reales del prompt que sale de la skill (references/ejemplo-tormenta.md), en el inglés en que va a Kling. */
const ANIME_SHOTS: { t: string; text: string; hit?: boolean }[] = [
  { t: "0:06-0:10", text: "Camera races low beside REN as she runs up the legs of the red water tank; KAITO's lightning chases her…" },
  { t: "0:13-0:16", text: "Camera static at roof level. Three impact frames: violet screen with black silhouettes…" },
  { t: "0:20-0:23", text: "Camera at chest height, held still, total silence.", hit: true },
  { t: "0:23-0:27", text: "Camera tracks sideways with the blow, shaking hard…" },
];
const BIG = "headline";

const TYPE_STYLE: Record<string, string> = {
  model: "border-white/10 bg-white/[0.06] text-fg-2",
  feature: "border-lime/20 bg-lime/10 text-lime",
  skill: "border-lime/20 bg-lime/10 text-lime",
  provider: "border-pink/25 bg-pink/10 text-pink-400",
};

function TypeTag({ type }: { type: string }) {
  const { t } = useI18n();
  return (
    <span className={clsx("rounded border px-1.5 py-0.5 font-mono text-[11px] font-medium tracking-[0.04em] uppercase", TYPE_STYLE[type])}>
      {t.news.types[type as keyof typeof t.news.types]}
    </span>
  );
}

/** Texto con las menciones @nombre resaltadas, como en el chat del estudio. */
function Mentions({ text }: { text: string }) {
  return (
    <>
      {text.split(/(@\w+)/).map((part, i) =>
        part.startsWith("@") ? (
          <span key={i} className="rounded bg-lime/15 px-1 font-mono text-lime">
            {part}
          </span>
        ) : (
          part
        ),
      )}
    </>
  );
}

/** Novedades al estilo de los banners de Higgsfield: video a sangre, tipografía enorme y ejemplos reales hechos en el estudio. */
function News() {
  const { t } = useI18n();
  const n = t.news;
  return (
    <section id="novedades" className={clsx(WRAP, "scroll-mt-6")}>
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="flex items-center gap-2 font-mono text-[12.5px] tracking-[0.12em] text-lime uppercase">
            <i className="inline-block size-2 animate-pulse rounded-full bg-lime" /> {n.updated}
          </p>
          <h2 className={clsx(BIG, "mt-3 text-[64px] md:text-[128px]")}>{n.title}</h2>
          <p className="mt-4 max-w-[620px] text-[17px] leading-normal text-fg-2">{n.body}</p>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        {/* Kling 4.5: el clip a sangre y el nombre enorme encima. */}
        <article className="group relative min-h-[420px] overflow-hidden rounded-2xl bg-black lg:col-span-7 lg:min-h-[520px]">
          <LoopVideo src={`${M}/kling45-tejados.mp4`} poster={`${M}/kling45-tejados.jpg`} label="Kling 4.5 Preview" className="absolute inset-0 size-full object-cover transition-transform duration-700 group-hover:scale-[1.03]" />
          <div className="absolute inset-0 bg-[linear-gradient(180deg,rgba(0,0,0,0.55)_0%,transparent_35%,transparent_50%,rgba(0,0,0,0.9)_100%)]" />
          <div className="absolute top-5 left-6 flex items-center gap-2">
            <TypeTag type="model" />
            <span className="rounded bg-lime px-1.5 py-0.5 font-mono text-[11px] font-bold tracking-[0.04em] text-ink uppercase">{t.models.fresh}</span>
          </div>
          <div className="absolute inset-x-6 bottom-6">
            <p className={clsx(BIG, "text-[76px] drop-shadow-[0_4px_24px_rgba(0,0,0,0.6)] md:text-[124px]")}>
              Kling <span className="text-lime">4.5</span>
              <span className="ml-3 align-top text-[22px] tracking-[0.02em] md:text-[34px]">{n.kling.sub}</span>
            </p>
            <p className="mt-4 flex flex-wrap gap-2">
              {n.kling.spec.map((x) => (
                <span key={x} className="rounded-full border border-white/20 bg-black/40 px-3 py-1 font-mono text-[12px] text-fg backdrop-blur">
                  {x}
                </span>
              ))}
            </p>
            <p className="mt-4 max-w-[560px] font-mono text-[11.5px] leading-[1.6] text-fg-2">
              <span className="text-lime">{n.kling.made}:</span> “{n.kling.prompt}”
            </p>
          </div>
        </article>

        {/* HappyWan: antes y después del mismo video. */}
        <article className="relative min-h-[420px] overflow-hidden rounded-2xl bg-black lg:col-span-5 lg:min-h-[520px]">
          <BeforeAfter before={`${M}/happywan-src`} after={`${M}/happywan-out`} labels={[n.happy.before, n.happy.after]} />
          <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-[linear-gradient(180deg,transparent,rgba(0,0,0,0.92))] px-6 pt-24 pb-6">
            <p className={clsx(BIG, "text-[46px] sm:text-[58px] md:text-[80px]")}>
              Happy<span className="text-lime">Wan</span>
            </p>
            <p className="mt-3 max-w-[420px] text-[14.5px] leading-normal text-fg-2">{n.happy.spec}</p>
          </div>
        </article>

        {/* /escena-anime: la idea y las tomas reales que escribe la skill. */}
        <article className="relative overflow-hidden rounded-2xl bg-[radial-gradient(120%_90%_at_100%_0%,rgba(209,254,23,0.16),transparent_55%),#0d0e10] p-6 ring-1 ring-white/10 md:p-8 lg:col-span-7">
          <p className="flex flex-wrap items-center gap-2.5">
            <TypeTag type="skill" />
            <span className="font-mono text-[12px] text-fg-3">{n.anime.date}</span>
          </p>
          <p className={clsx(BIG, "mt-4 font-mono text-[32px] whitespace-nowrap text-lime not-italic sm:text-[44px] md:text-[72px]")}>/escena-anime</p>
          <p className="mt-5 text-[13px] font-medium tracking-[0.08em] text-fg-3 uppercase">{n.anime.ideaLabel}</p>
          <p className="mt-1.5 text-[22px] leading-snug font-[650] tracking-[-0.02em] md:text-[28px]">“{n.anime.idea}”</p>
          <p className="mt-6 text-[13px] font-medium tracking-[0.08em] text-fg-3 uppercase">{n.anime.outLabel}</p>
          <ol className="mt-2 space-y-1.5 rounded-xl bg-black/50 p-4 font-mono text-[12.5px] leading-[1.55] ring-1 ring-white/5">
            {ANIME_SHOTS.map((s) => (
              <li key={s.t} className={clsx("grid grid-cols-[84px_1fr] gap-3", s.hit ? "text-lime" : "text-fg-2")}>
                <span className={s.hit ? "text-lime" : "text-fg-3"}>{s.t}</span>
                <span>{s.text}</span>
              </li>
            ))}
          </ol>
          <div className="mt-5 flex flex-wrap items-center justify-between gap-4">
            <p className="flex flex-wrap gap-2">
              {n.anime.stats.map((x) => (
                <span key={x} className="rounded-full bg-white/[0.07] px-3 py-1 font-mono text-[12px] text-fg">
                  {x}
                </span>
              ))}
            </p>
            <a href={`${REPO}/blob/main/src/hf_studio/builtin_skills/escena-anime/references/ejemplo-tormenta.md`} className="inline-flex items-center gap-2 text-sm font-medium text-fg hover:text-lime">
              {n.anime.cta} <ArrowRight className="size-4" />
            </a>
          </div>
          <p className="mt-5 max-w-[620px] text-[14.5px] leading-normal text-fg-2">{n.anime.desc}</p>
        </article>

        {/* @nombre: la foto de Nebula se vuelve @nebula. */}
        <article className="flex flex-col overflow-hidden rounded-2xl bg-surface-2 lg:col-span-5">
          <div className="relative h-[300px] overflow-hidden bg-[#ecebe9]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`${M}/nebula-ref.jpg`} alt="@nebula" loading="lazy" className="absolute inset-0 size-full object-cover object-[50%_30%]" />
            <div className="absolute inset-0 bg-[linear-gradient(180deg,transparent_45%,rgba(0,0,0,0.85))]" />
            <span className="absolute top-4 left-4 flex items-center gap-1.5 rounded-lg bg-black/70 px-2.5 py-1.5 text-[13px] text-fg backdrop-blur">
              <AtSign className="size-3.5" /> {n.names.button}
            </span>
            <p className={clsx(BIG, "absolute bottom-4 left-5 text-[64px] text-lime not-italic md:text-[84px]")}>@nebula</p>
          </div>
          <div className="flex flex-1 flex-col p-6">
            <p className="flex flex-wrap items-center gap-2.5">
              <TypeTag type="feature" />
              <span className="font-mono text-[12px] text-fg-3">{n.names.date}</span>
              <span className="flex items-center gap-1 text-[12.5px] text-lime">
                <Check className="size-3.5" /> <Mentions text={n.names.saved} />
              </span>
            </p>
            <p className="mt-4 ml-auto max-w-[92%] rounded-xl rounded-br-sm bg-surface-4 px-3.5 py-2.5 text-[15px] text-fg">
              <Mentions text={n.names.message} />
            </p>
            <h3 className="card-title mt-5 text-[26px]">{n.names.title}</h3>
            <p className="mt-2 text-[14.5px] leading-normal text-fg-2">{n.names.desc}</p>
          </div>
        </article>
      </div>

      <ol className="mt-4 divide-y divide-line overflow-hidden rounded-2xl bg-surface-2">
        {n.items.map((item) => (
          <li key={item.name} className="grid gap-x-6 gap-y-2 px-6 py-5 transition-colors hover:bg-white/[0.03] md:grid-cols-[180px_minmax(0,330px)_1fr] md:items-center">
            <span className="flex items-center gap-3">
              <span className="w-[52px] font-mono text-[12.5px] text-fg-3">{item.date}</span>
              <TypeTag type={item.type} />
            </span>
            <span className="card-title text-[24px] md:text-[28px]">{item.name}</span>
            <span className="text-[14.5px] leading-normal text-fg-2">{item.desc}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Tour() {
  const { t } = useI18n();
  const tour = t.tour;
  return (
    <section id="interfaz" className={`${WRAP} scroll-mt-6`}>
      <div className="mb-8 max-w-3xl">
        <Kicker>{tour.kicker}</Kicker>
        <h2 className="headline mt-2 text-[52px] md:text-[88px]">{tour.title}</h2>
        <p className="mt-3 text-[17px] text-fg-2">{tour.body}</p>
      </div>
      <figure className="overflow-hidden rounded-xl border border-line bg-surface-2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={`${M}/ui-home.webp`} alt={tour.home} loading="lazy" className="aspect-[16/10] w-full object-cover object-top" />
      </figure>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        {tour.cards.map((c) => (
          <figure key={c.src} className="overflow-hidden rounded-xl border border-line bg-surface-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`${M}/${c.src}.webp`} alt={c.title} loading="lazy" className="aspect-[3/2] w-full object-cover object-top" />
            <figcaption className="px-5 py-4">
              <p className="card-title text-[22px]">{c.title}</p>
              <p className="mt-1.5 text-[15px] leading-snug text-fg-3">{c.desc}</p>
            </figcaption>
          </figure>
        ))}
      </div>
    </section>
  );
}

/** Cada capacidad con su propia imagen o video: generaciones reales de esa técnica o ilustraciones hechas con Seedream 5.5. */
const CAP_MEDIA: Record<string, { type: "video" | "image"; src: string; position?: string }> = {
  "text-to-video": { type: "video", src: "texto-a-video-montana" },
  frames: { type: "video", src: "cafe" },
  references: { type: "video", src: "referencias-ugc", position: "object-[50%_30%]" },
  "video-edit": { type: "image", src: "cap-editar-video" },
  "video-extend": { type: "image", src: "cap-extender" },
  motion: { type: "video", src: "gato-genjutsu", position: "object-[50%_55%]" },
  "object-swap": { type: "image", src: "cap-genjutsu", position: "object-[50%_40%]" },
  "text-to-image": { type: "image", src: "capuchino", position: "object-[50%_62%]" },
  "image-edit": { type: "image", src: "tienda-chicle", position: "object-[50%_25%]" },
  "text-in-image": { type: "image", src: "cap-texto" },
  upscale: { type: "image", src: "cap-upscale" },
  "3d": { type: "image", src: "cap-3d" },
};

function Capabilities() {
  const { t } = useI18n();
  return (
    <section id="capacidades" className={`${WRAP} scroll-mt-6`}>
      <div className="mb-8 max-w-3xl">
        <h2 className="headline text-[52px] md:text-[88px]">{t.caps.title}</h2>
        <p className="mt-3 text-[17px] text-fg-2">{t.caps.body}</p>
      </div>
      <div className="grid grid-cols-1 gap-x-6 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
        {t.caps.items.map((c) => {
          const real = CAP_MEDIA[c.art];
          const cls = clsx("size-full object-cover transition-transform duration-700 group-hover:scale-[1.03]", real?.position);
          return (
            <div key={c.art} className="group">
              <div className="grain relative aspect-[16/9] overflow-hidden rounded-xl bg-surface-3">
                {real?.type === "video" ? (
                  <LoopVideo src={`${M}/${real.src}.mp4`} poster={`${M}/${real.src}.jpg`} className={cls} />
                ) : (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={real ? `${M}/${real.src}.webp` : `/art/${c.art}.webp`} alt="" loading="lazy" className={cls} />
                )}
              </div>
              <p className="card-title mt-4 text-[21px]">{c.title}</p>
              <p className="mt-1 text-[16px] text-fg-3">{c.desc}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}

const THREE_D_MODELS = ["Meshy T3 Preview", "Meshy 7.5", "Seed3D 3.0", "Tripo H3.5", "Hunyuan3D 3.6", "Trellis 2"];

/** Sección 3D: a dónde llevan «3D» de la barra y el botón de la portada. */
function ThreeD() {
  const { t } = useI18n();
  const d = t.threeD;
  return (
    <section id="3d" className={`${WRAP} scroll-mt-6`}>
      <div className="grid overflow-hidden rounded-xl border border-line bg-surface-2 lg:grid-cols-2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={`${M}/cap-3d.webp`} alt="" loading="lazy" className="aspect-[16/9] size-full object-cover lg:aspect-auto" />
        <div className="flex flex-col justify-center p-6 md:p-10">
          <Kicker>{d.kicker}</Kicker>
          <h2 className="headline mt-3 text-[44px] md:text-[64px]">{d.title}</h2>
          <p className="mt-4 text-[17px] text-fg-2">{d.body}</p>
          <ul aria-label={d.modelsLabel} className="mt-5 flex flex-wrap gap-2">
            {THREE_D_MODELS.map((name) => (
              <li key={name} className="rounded-md bg-surface-3 px-2.5 py-1 text-[13px] font-medium text-fg-2">
                {name}
              </li>
            ))}
          </ul>
          <p className="mt-5 text-[15px] leading-snug text-fg-3">{d.where}</p>
          <a href="#empezar" className={clsx(BTN_W, "mt-6 self-start")}>
            <Zap className="size-4" /> {d.cta}
          </a>
        </div>
      </div>
    </section>
  );
}

function Spaces() {
  const { t } = useI18n();
  const sp = t.spaces;
  return (
    <section id="spaces" className={`${WRAP} scroll-mt-6`}>
      <div className="mb-8 max-w-3xl">
        <Kicker>{sp.kicker}</Kicker>
        <h2 className="headline mt-3 text-[52px] md:text-[88px]">{sp.title}</h2>
        <p className="mt-3 text-[17px] text-fg-2">{sp.body}</p>
      </div>
      <figure className="mx-auto max-w-[1000px] overflow-hidden rounded-xl border border-line bg-surface-2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={`${M}/spaces-lienzo.webp`} alt={sp.shot} width={1911} height={858} loading="lazy" className="w-full" />
        <figcaption className="px-4 py-3 text-[14px] font-medium text-fg-2">{sp.shot}</figcaption>
      </figure>
      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {sp.points.map((pt) => (
          <div key={pt.title} className="flex flex-col rounded-xl border border-line bg-surface-2 p-5">
            <p className="card-title text-[20px]">{pt.title}</p>
            <p className="mt-1.5 text-[15px] leading-snug text-fg-3">{pt.desc}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

// Cotización real de HF Studio el 2026-12-18 (Seedance 2.5 texto a video, 10 s, 720p).
const PRICES = [
  { name: "APIMart", perSec: 0.216, usd: 2.16 },
  { name: "Higgsfield", perSec: 0.2647, usd: 2.647 },
];

/** Generación real (job 5cde1f72, 2026-10-30, Wan 3.0 imagen a video), cotizada en los tres proveedores el 2026-12-18. */
const DEMO_PROMPT =
  "Locked-off static camera, photorealistic horror film look, night… A rotting skeleton pulls itself out of the grave… wraps both bony hands around the Frankenstein granizado cup and holds it up toward the camera…";
const DEMO_QUOTES = [
  { name: "APIMart", usd: 0.3288 },
  { name: "Higgsfield", usd: 0.375 },
  { name: "KIE", usd: 0.4 },
];
// Duración de cada paso: pedir, cotizar, elegir, resultado.
const DEMO_STEPS = [2600, 1600, 1300, 5200];

/** Pedido → cotización en cada proveedor → generación en el más barato, en bucle mientras está a la vista. */
function RouteDemo() {
  const { t } = useI18n();
  const d = t.providers.demo;
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  const [step, setStep] = useState(0);
  const [typed, setTyped] = useState(0);
  const [still, setStill] = useState(false);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- preferencia del sistema, solo en el cliente
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) setStill(true);
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { threshold: 0.35 });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (!visible || still) return;
    const id = setTimeout(() => setStep((s) => (s + 1) % DEMO_STEPS.length), DEMO_STEPS[step]);
    return () => clearTimeout(id);
  }, [visible, still, step]);

  useEffect(() => {
    if (step !== 0 || !visible || still) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reinicia la escritura en cada vuelta
    setTyped(0);
    const per = (DEMO_STEPS[0] - 500) / DEMO_PROMPT.length;
    const id = setInterval(() => setTyped((n) => Math.min(n + 1, DEMO_PROMPT.length)), per);
    return () => clearInterval(id);
  }, [step, visible, still]);

  const s = still ? 3 : step;
  const shown = still || s > 0 ? DEMO_PROMPT.length : typed;
  const lit = (n: number) => (s >= n ? "border-lime/40 bg-surface-2" : "border-line bg-surface-1");

  return (
    <div ref={ref} className="mb-4 grid items-stretch gap-3 lg:grid-cols-[1fr_28px_1fr_28px_1.15fr] [&>*]:min-w-0">
      {/* 1 · Pides */}
      <div className={clsx("flex flex-col rounded-xl border p-5 transition-colors duration-500", lit(0))}>
        <p className="font-mono text-[12px] tracking-[0.08em] text-fg-3 uppercase">1 · {d.ask}</p>
        <div className="mt-4 flex items-start gap-2.5">
          <span className="grid size-7 shrink-0 place-items-center rounded-full bg-surface-4">
            <User className="size-3.5" />
          </span>
          <p className="min-h-[132px] rounded-lg rounded-tl-sm bg-surface-4 px-3.5 py-2.5 font-mono text-[12.5px] leading-[1.65] text-fg">
            {DEMO_PROMPT.slice(0, shown)}
            {s === 0 && !still && <span className="caret text-lime">▍</span>}
          </p>
        </div>
        <div className="mt-auto flex flex-wrap gap-1.5 pt-4 text-[12px] font-semibold text-fg-2">
          {["Wan 3.0", "5 s", "720p", d.ref].map((c) => (
            <span key={c} className="rounded-md bg-white/[0.06] px-2 py-1">
              {c}
            </span>
          ))}
        </div>
      </div>

      <Flow on={s >= 1} />

      {/* 2 · Cotiza */}
      <div className={clsx("flex flex-col rounded-xl border p-5 transition-colors duration-500", lit(1))}>
        <p className="font-mono text-[12px] tracking-[0.08em] text-fg-3 uppercase">2 · {d.quote}</p>
        <div className="mt-4 flex flex-col gap-2.5">
          {DEMO_QUOTES.map((q, i) => {
            const win = i === 0 && s >= 2;
            const priced = s >= 1;
            return (
              <div
                key={q.name}
                className={clsx(
                  "flex items-center justify-between rounded-lg border px-3.5 py-3 font-mono text-[13.5px] transition-all duration-500",
                  win ? "border-lime bg-lime/10 text-fg" : s >= 2 ? "border-line text-fg-3 opacity-60" : "border-line text-fg",
                )}
                style={{ transitionDelay: s === 1 ? `${i * 250}ms` : "0ms" }}
              >
                <span className="flex items-center gap-2">
                  {q.name}
                  {win && <span className="rounded-[3px] bg-lime px-1.5 py-0.5 text-[11px] font-semibold text-ink">{t.providers.cheapest}</span>}
                </span>
                {priced ? <span>${q.usd.toFixed(2)}</span> : <span className="shimmer h-4 w-14 rounded" />}
              </div>
            );
          })}
        </div>
        <p className={clsx("mt-auto pt-4 text-[13.5px] font-semibold text-lime transition-opacity duration-500", s >= 2 ? "opacity-100" : "opacity-0")}>{d.saves}</p>
      </div>

      <Flow on={s >= 3} />

      {/* 3 · Resultado */}
      <div className={clsx("flex flex-col rounded-xl border p-5 transition-colors duration-500", lit(3))}>
        <p className="font-mono text-[12px] tracking-[0.08em] text-fg-3 uppercase">3 · {d.result}</p>
        <div className="relative mt-4 aspect-[4/3] overflow-hidden rounded-lg bg-black">
          <DemoVideo play={s >= 3} />
          <div className={clsx("absolute inset-0 grid place-items-center bg-surface-3 transition-opacity duration-700", s >= 3 ? "pointer-events-none opacity-0" : "opacity-100")}>
            <span className="flex items-center gap-2 font-mono text-[12.5px] text-fg-3">
              <span className="size-1.5 animate-pulse-soft rounded-full bg-lime" /> {s >= 2 ? d.generating : d.waiting}
            </span>
          </div>
        </div>
        <p className="mt-auto pt-4 font-mono text-[12.5px] text-fg-3">{d.done}</p>
      </div>
    </div>
  );
}

function Flow({ on }: { on: boolean }) {
  return (
    <div className="flex items-center justify-center max-lg:h-6 max-lg:rotate-90" aria-hidden>
      <ArrowRight className={clsx("size-5 transition-all duration-500", on ? "translate-x-0.5 text-lime" : "text-fg-4")} />
    </div>
  );
}

function DemoVideo({ play }: { play: boolean }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    if (play) {
      v.currentTime = 0;
      v.play().catch(() => {});
    } else v.pause();
  }, [play]);
  return <video ref={ref} src={`${M}/wan-esqueleto.mp4`} poster={`${M}/wan-esqueleto.jpg`} muted playsInline preload="metadata" aria-hidden className="size-full object-cover object-[50%_62%]" />;
}

function Providers() {
  const { t } = useI18n();
  const p = t.providers;
  const usd = (n: number, d = 2) => `$${n.toFixed(d)}`;
  return (
    <section id="proveedores" className={clsx(WRAP, "scroll-mt-6")}>
      <div className="mb-10 max-w-3xl">
        <h2 className="headline text-[52px] md:text-[88px]">{p.title}</h2>
        <p className="mt-2.5 max-w-[620px] text-[16px] leading-normal text-fg-2">{p.body}</p>
      </div>
      <RouteDemo />
      <div className="grid gap-4 lg:grid-cols-[1fr_1.1fr] [&>*]:min-w-0">
        <div className="flex flex-col rounded-xl border border-line bg-surface-1 p-6 md:p-[34px]">
          <h3 className="card-title text-[28px]">{p.example}</h3>
          <p className="mt-2.5 text-[15px] leading-normal text-fg-2">{p.exampleBody}</p>
          <table className="mt-6 w-full border-collapse font-mono text-[13.5px]">
            <thead>
              <tr>
                {p.cols.map((c, i) => (
                  <th key={c} className={clsx("pb-3 text-[12px] font-medium tracking-[0.06em] text-fg-3 uppercase", i === 0 ? "text-left" : "text-right")}>
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {PRICES.map((x, i) => (
                <tr key={x.name} className={i === 0 ? "text-fg" : "text-fg-3"}>
                  <td className="border-t border-line py-3.5">
                    {x.name}
                    {i === 0 && <span className="ml-2 rounded-[3px] bg-lime px-1.5 py-0.5 text-[11px] font-semibold text-ink">{p.cheapest}</span>}
                  </td>
                  <td className="border-t border-line py-3.5 text-right">{usd(x.perSec, 4)}</td>
                  <td className="border-t border-line py-3.5 text-right">{usd(x.usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-auto pt-6 text-[15px] font-semibold text-lime">{p.saves}</p>
        </div>
        <div className="rounded-xl border border-line bg-surface-1 p-6 md:p-[34px]">
          <h3 className="card-title text-[28px]">{p.mcp.title}</h3>
          <p className="mt-2.5 text-[15px] leading-normal text-fg-2">{p.mcp.body}</p>
          <pre className="thin-scrollbar mt-6 overflow-x-auto rounded-[10px] border border-line bg-[#0c0c0d] px-6 py-5 font-mono text-[13.5px] leading-[1.85] text-fg-2">
            <span className="text-fg-3">{p.mcp.install}</span>
            {"\n"}
            {["setup", "start", "connect claude-code"].map((c) => (
              <span key={c} className="block">
                <span className="text-lime">uv run</span> <span className="text-fg">hf-studio {c}</span>
              </span>
            ))}
            {"\n"}
            <span className="text-fg-3">{p.mcp.chat}</span>
            {"\n"}
            <span className="text-fg">&quot;{p.mcp.ask}&quot;</span>
            {"\n"}
            <span className="text-fg-3">{p.mcp.reply}</span>
          </pre>
        </div>
      </div>
      <div className="mt-4 grid gap-x-8 gap-y-6 border-t border-line pt-8 sm:grid-cols-2 lg:grid-cols-3">
        {p.points.map((pt) => (
          <div key={pt.title}>
            <p className="card-title text-[18px]">{pt.title}</p>
            <p className="mt-1.5 text-[14.5px] leading-normal text-fg-3">{pt.desc}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

const FEAT_MEDIA = [
  { href: "#todo", type: "video", src: "editing-room", position: "object-center" },
  { href: "#todo", type: "video", src: "content-factory", position: "object-[50%_30%]" },
  { href: "#todo", type: "video", src: "cinema-malteada", position: "object-[50%_30%]" },
] as const;

function Feats() {
  const { t } = useI18n();
  const f = t.feats;
  return (
    <section className={WRAP}>
      <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
        <h2 className="headline text-[52px] md:text-[88px]">{f.title}</h2>
        <a href="#todo" className="flex items-center gap-2 text-sm font-medium text-fg-2 hover:text-fg">
          {f.all} <ArrowRight className="size-4" />
        </a>
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        {f.items.map((it, i) => {
          const media = FEAT_MEDIA[i];
          const cls = clsx("size-full object-cover transition-transform duration-[600ms] group-hover:scale-[1.03]", "position" in media && media.position);
          return (
            <a key={it.k} href={media.href} className="group flex flex-col overflow-hidden rounded-xl bg-surface-2 transition-colors hover:bg-surface-3">
              <div className="aspect-[8/9] overflow-hidden bg-black">
                {media.type === "video" ? (
                  <LoopVideo src={`${M}/${media.src}.mp4`} poster={`${M}/${media.src}.jpg`} className={cls} />
                ) : (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={`${M}/${media.src}.webp`} alt="" loading="lazy" className={cls} />
                )}
              </div>
              <div className="px-6 pt-5 pb-6">
                <Kicker>{it.k}</Kicker>
                <h3 className="card-title mt-2 text-[28px]">{it.title}</h3>
                <p className="mt-2 text-[14.5px] leading-normal text-fg-2">{it.desc}</p>
              </div>
            </a>
          );
        })}
      </div>
    </section>
  );
}

function Card({ title, body, children, className }: { title: string; body: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={clsx("flex flex-col gap-4 rounded-xl border border-line bg-surface-2 p-6", className)}>
      <div>
        <p className="card-title text-[22px]">{title}</p>
        <p className="mt-1 text-[15px] leading-snug text-fg-3">{body}</p>
      </div>
      {children}
    </div>
  );
}

function Audio() {
  const { t } = useI18n();
  const a = t.audio;
  const sfx = ["sfx-trueno", "sfx-murcielagos", "sfx-caja", "sfx-camara", "sfx-campana", "sfx-risa"];
  return (
    <section id="audio" className={`${WRAP} scroll-mt-6`}>
      <div className="mb-8 max-w-3xl">
        <Kicker>{a.kicker}</Kicker>
        <h2 className="headline mt-2 text-[52px] md:text-[88px]">{a.title}</h2>
        <p className="mt-3 text-[17px] text-fg-2">{a.body}</p>
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Card title={a.voiceChange.title} body={a.voiceChange.body}>
          <VoiceCompare before={`${M}/voz-antes.mp4`} after={`${M}/voz-despues.mp4`} labels={a.voiceChange} />
        </Card>
        <div className="grid gap-4 sm:grid-cols-2">
          <Card title={a.tts.title} body={a.tts.body} className="sm:col-span-2">
            <p className="text-[15px] leading-relaxed text-fg-2 italic">{a.tts.quote}</p>
            <AudioPlayer src={`${M}/tts-promo.mp3`} label="eleven_v4" sub="ElevenLabs · text_to_speech" />
          </Card>
          <Card title={a.free.title} body={a.free.body}>
            <div className="mt-auto flex flex-col gap-2">
              <AudioPlayer src={`${M}/free-gonzalo.mp3`} label={a.free.voices[0]} sub="edge-tts" />
              <AudioPlayer src={`${M}/free-salome.mp3`} label={a.free.voices[1]} sub="edge-tts" />
            </div>
          </Card>
          <Card title={a.music.title} body={a.music.body}>
            <div className="mt-auto">
              <AudioPlayer src={`${M}/music-promo.mp3`} label="Tech launch · 118 BPM" sub="ElevenLabs · compose_music" />
            </div>
          </Card>
          <Card title={a.sfx.title} body={a.sfx.body} className="sm:col-span-2">
            <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
              {sfx.map((s, i) => (
                <SfxPad key={s} src={`${M}/${s}.mp3`} label={a.sfx.items[i]} />
              ))}
            </div>
          </Card>
        </div>
      </div>
    </section>
  );
}

function CopyLine({ text }: { text: string }) {
  const { t } = useI18n();
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      onClick={() => {
        navigator.clipboard?.writeText(text).then(() => {
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        });
      }}
      className="flex items-center gap-1.5 rounded-lg bg-surface-5 px-2.5 py-1 text-[12px] font-semibold text-fg-2 hover:text-fg"
    >
      {done ? <Check className="size-3.5 text-lime" /> : <Copy className="size-3.5" />}
      {done ? t.start.copied : t.start.copy}
    </button>
  );
}

function Agents() {
  const { t } = useI18n();
  const g = t.agents;
  const connect = "uv run hf-studio connect claude-code";
  return (
    <section id="agentes" className={`${WRAP} scroll-mt-6`}>
      <div className="grid gap-4 lg:grid-cols-2 [&>*]:min-w-0">
        <div className="grain relative min-h-[520px] overflow-hidden rounded-xl bg-surface-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/art/mcp.webp" alt="" className="absolute inset-0 size-full object-cover" />
          <div className="absolute inset-0 bg-gradient-to-r from-black/80 via-black/50 to-black/20" />
          <div className="relative flex h-full flex-col justify-between gap-8 p-8 md:p-10">
            <div>
              <Kicker>{g.kicker}</Kicker>
              <p className="headline mt-3 text-[52px] md:text-[76px]">{g.title1}</p>
              <p className="headline text-[52px] text-lime md:text-[76px]">{g.title2}</p>
              <p className="mt-5 max-w-lg text-[17px] leading-relaxed text-white/85">{g.body}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              {["Claude Code", "Codex", "Claude Desktop", "ChatGPT"].map((c) => (
                <span key={c} className="rounded-xl border border-white/15 bg-black/40 px-3 py-1.5 text-[14px] font-semibold backdrop-blur">
                  {c}
                </span>
              ))}
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-4">
          <div className="flex flex-1 flex-col gap-3 rounded-xl border border-line bg-surface-1 p-5 font-mono text-[13.5px] leading-relaxed md:p-6">
            <div className="flex items-center gap-2 pb-2 text-fg-3">
              <Terminal className="size-4" /> <span className="font-sans text-[13px] font-semibold">claude</span>
            </div>
            <p className="self-end rounded-2xl rounded-br-md bg-surface-4 px-4 py-2.5 font-sans text-[15px]">{g.chat.user}</p>
            <div className="flex flex-col gap-1">
              {g.chat.tools.map((tool) => (
                <p key={tool} className="text-fg-3">
                  <span className="text-success">●</span> hf-studio · <span className="text-fg-2">{tool}</span>
                </p>
              ))}
            </div>
            <p className="max-w-[90%] rounded-2xl rounded-bl-md border border-lime/30 bg-lime/10 px-4 py-2.5 font-sans text-[15px] text-lime-300">{g.chat.quote}</p>
            <p className="self-end rounded-2xl rounded-br-md bg-surface-4 px-4 py-2.5 font-sans text-[15px]">{g.chat.ok}</p>
            <div className="flex flex-col gap-1">
              {["generate (quote_id)", "get_generation → terminal", "download_outputs"].map((tool) => (
                <p key={tool} className="text-fg-3">
                  <span className="text-success">●</span> hf-studio · <span className="text-fg-2">{tool}</span>
                </p>
              ))}
            </div>
            <p className="font-sans text-[15px] text-fg">✓ {g.chat.done}</p>
          </div>
          <div className="rounded-xl border border-line bg-surface-2 p-5">
            <div className="flex items-center justify-between gap-3">
              <p className="text-[15px] font-semibold">{g.connect}</p>
              <CopyLine text={connect} />
            </div>
            <pre className="thin-scrollbar mt-3 overflow-x-auto rounded-xl bg-surface-1 px-4 py-3 font-mono text-[14px] text-lime-300">$ {connect}</pre>
            <p className="mt-3 flex gap-2 text-[14px] leading-snug text-fg-3">
              <ShieldCheck className="mt-0.5 size-4 shrink-0 text-lime" /> {g.rule}
            </p>
            <p className="mt-2 flex gap-2 text-[14px] leading-snug text-fg-3">
              <Terminal className="mt-0.5 size-4 shrink-0 text-lime" />
              <span>
                {g.forAgents.split(/(\{llms\}|\{agents\})/).map((part, i) =>
                  part === "{llms}" ? (
                    <a key={i} href="/llms.txt" className="font-mono text-fg-2 underline underline-offset-2 hover:text-lime">
                      llms.txt
                    </a>
                  ) : part === "{agents}" ? (
                    <a key={i} href={`${REPO}/blob/main/AGENTS.md`} className="font-mono text-fg-2 underline underline-offset-2 hover:text-lime">
                      AGENTS.md
                    </a>
                  ) : (
                    part
                  ),
                )}
              </span>
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

const MORE_ICONS = { wand: Wand2, library: Library, coins: Coins, layers: Layers, sparkles: Sparkles, book: BookOpen, shield: ShieldCheck, shapes: Shapes, repeat: Repeat, clapper: Clapperboard, bot: Bot, film: Film, scissors: Scissors };

function More() {
  const { t } = useI18n();
  const shots = ["ui-estudio-imagen", "ui-modelos", "ui-casos-de-uso"];
  return (
    <section id="todo" className={`${WRAP} scroll-mt-6`}>
      <h2 className="headline mb-8 text-[52px] md:text-[88px]">{t.more.title}</h2>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {t.more.items.map((m) => {
          const Icon = MORE_ICONS[m.icon as keyof typeof MORE_ICONS];
          return (
            <div key={m.title} className="flex min-h-[170px] flex-col rounded-xl border border-line bg-surface-2 p-5 transition-colors hover:border-line-2 hover:bg-surface-3">
              <Icon className="size-6" strokeWidth={2.2} />
              <div className="mt-auto pt-6">
                <p className="card-title text-[22px]">{m.title}</p>
                <p className="mt-1.5 text-[15px] leading-snug text-fg-3">{m.desc}</p>
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-3">
        {shots.map((s, i) => (
          <figure key={s} className="overflow-hidden rounded-xl border border-line bg-surface-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`${M}/${s}.webp`} alt={t.more.shots[i]} loading="lazy" className="aspect-[16/10] w-full object-cover object-top" />
            <figcaption className="px-4 py-3 text-[14px] font-medium text-fg-2">{t.more.shots[i]}</figcaption>
          </figure>
        ))}
      </div>
    </section>
  );
}

/** Dónde corre el estudio: en tu máquina y en tu nube ya se puede; en línea, todavía no. */
function Ways() {
  const { t, locale } = useI18n();
  const deploy = `${REPO}/blob/main/${locale === "es" ? "README.es.md#desplegarlo-en-tu-propia-nube" : "README.md#deploy-it-to-your-own-cloud"}`;
  const links = ["#empezar", deploy, REPO];
  const icons = [Terminal, Cloud, Globe];
  return (
    <section id="formas" className={`${WRAP} scroll-mt-6`}>
      <div className="max-w-3xl">
        <Kicker>{t.ways.kicker}</Kicker>
        <h2 className="headline mt-2 text-[52px] md:text-[88px]">{t.ways.title}</h2>
        <p className="mt-3 text-[17px] leading-relaxed text-fg-2">{t.ways.body}</p>
      </div>
      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {t.ways.items.map((w, i) => {
          const Icon = icons[i];
          const soon = i === 2;
          return (
            <div key={w.title} className={clsx("flex flex-col rounded-xl border p-6", soon ? "border-dashed border-line-2 bg-surface-1/60" : "border-line bg-surface-1")}>
              <div className="flex items-center justify-between">
                <span className="flex size-11 items-center justify-center rounded-xl bg-lime/10 text-lime">
                  <Icon className="size-5" />
                </span>
                <span className={clsx("rounded-md px-2 py-1 text-[12px] font-bold", soon ? "bg-surface-4 text-fg-2" : "bg-lime/20 text-lime")}>
                  {soon ? t.ways.soon : t.ways.available}
                </span>
              </div>
              <h3 className="card-title mt-5 text-[26px]">{w.title}</h3>
              <p className="mt-2 text-[15px] leading-relaxed text-fg-2">{w.desc}</p>
              <ul className="mt-5 grid gap-2">
                {w.points.map((p) => (
                  <li key={p} className="flex items-center gap-2 text-[14px] text-fg-2">
                    <Check className="size-4 shrink-0 text-lime" /> {p}
                  </li>
                ))}
              </ul>
              <a
                href={links[i]}
                className={clsx(
                  "mt-6 flex items-center gap-2 self-start rounded-xl px-4 py-2.5 text-[14px] font-semibold",
                  soon ? "border border-line-2 text-fg hover:bg-surface-3" : "bg-lime text-ink hover:bg-lime-400",
                )}
              >
                {w.cta} <ArrowRight className="size-4" />
              </a>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function Start() {
  const { t } = useI18n();
  const cmd = "git clone https://github.com/Jjat00/hf-studio.git\ncd hf-studio\n./dev.sh        # macOS, Linux, WSL\n.\\dev           # Windows";
  return (
    <section id="empezar" className={`${WRAP} scroll-mt-6`}>
      <div className="grid gap-8 rounded-xl border border-line bg-surface-1 p-6 md:p-10 lg:grid-cols-2 [&>*]:min-w-0">
        <div>
          <Kicker>{t.start.kicker}</Kicker>
          <h2 className="headline mt-2 text-[52px] md:text-[88px]">{t.start.title}</h2>
          <p className="mt-3 text-[17px] leading-relaxed text-fg-2">{t.start.body}</p>
          <ul className="mt-6 grid gap-2 sm:grid-cols-2">
            {t.start.reqs.map((r) => (
              <li key={r} className="flex items-center gap-2 text-[15px] text-fg-2">
                <Check className="size-4 text-lime" /> {r}
              </li>
            ))}
          </ul>
          <p className="mt-6 rounded-xl border border-lime/25 bg-lime/10 px-4 py-3 text-[15px] text-lime-300">{t.start.note}</p>
        </div>
        <div className="flex flex-col justify-center">
          <div className="rounded-xl border border-line bg-surface-2">
            <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
              <span className="flex gap-1.5">
                <span className="size-3 rounded-full bg-surface-5" />
                <span className="size-3 rounded-full bg-surface-5" />
                <span className="size-3 rounded-full bg-surface-5" />
              </span>
              <CopyLine text={"git clone https://github.com/Jjat00/hf-studio.git\ncd hf-studio\n./dev.sh"} />
            </div>
            <pre className="thin-scrollbar overflow-x-auto p-5 font-mono text-[14px] leading-7 text-fg">
              {cmd.split("\n").map((l) => (
                <span key={l} className="block">
                  <span className="text-fg-4">$ </span>
                  {l.split("#")[0]}
                  {l.includes("#") && <span className="text-fg-3">#{l.split("#")[1]}</span>}
                </span>
              ))}
            </pre>
          </div>
          <AgentPrompt title={t.start.agent} className="mt-4 bg-surface-2" />
          <a href={REPO} className="mt-4 flex items-center justify-center gap-2 self-start rounded-xl bg-lime px-5 py-3 text-[15px] font-semibold text-ink hover:bg-lime-400">
            README <ArrowRight className="size-4" />
          </a>
        </div>
      </div>
    </section>
  );
}

function Footer() {
  const { t } = useI18n();
  return (
    <footer>
      <div className="relative flex h-[520px] items-center overflow-hidden">
        <LoopVideo src={`${M}/ciudad.mp4`} poster={`${M}/ciudad.jpg`} className="absolute inset-0 size-full object-cover opacity-45" />
        <div className="absolute inset-0 bg-[linear-gradient(0deg,var(--color-page)_0%,rgba(10,10,11,.2)_40%,rgba(10,10,11,.2)_60%,var(--color-page)_100%)]" />
        <div className={clsx(WRAP, "relative flex flex-col items-center text-center")}>
          <Star className="size-9 text-lime" fill="currentColor" />
          <h2 className="headline mt-5 text-[48px] md:text-[84px]">{t.footer.title}</h2>
          <p className="mt-3.5 max-w-xl text-[16px] leading-normal text-fg-2">{t.footer.body}</p>
          <div className="mt-9 flex flex-wrap justify-center gap-3">
            <a href={REPO} className={BTN_W}>
              <GitHubMark className="size-4" /> {t.footer.cta}
            </a>
            <a href="#empezar" className={BTN_D}>
              <Zap className="size-4" /> {t.footer.install}
            </a>
          </div>
        </div>
      </div>
      <div className="mt-10 border-t border-line py-8">
        <div className={clsx(WRAP, "flex flex-col items-center justify-between gap-4 text-[13px] text-fg-3 md:flex-row")}>
          <div className="flex items-center gap-2.5">
            <Logo size={22} />
            <span className="font-semibold text-fg-2">HF Studio</span>
            <span>· MIT</span>
          </div>
          <p className="max-w-xl text-center">{t.footer.disclaimer}</p>
          <p>
            {t.footer.by}{" "}
            <a href={AUTHOR} className="font-semibold text-fg-2 hover:text-lime">
              Jaime Aza
            </a>
          </p>
        </div>
      </div>
    </footer>
  );
}

export function Landing() {
  return (
    <>
      <Nav />
      <Hero />
      <Stats />
      <main className="flex flex-col gap-24 pt-24 md:gap-[110px] md:pt-[110px]">
        <News />
        <Models />
        <Providers />
        <Feats />
        <ThreeD />
        <Capabilities />
        <Spaces />
        <Audio />
        <Agents />
        <Tour />
        <More />
        <Ways />
        <Start />
      </main>
      <Footer />
    </>
  );
}
