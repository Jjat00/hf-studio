import { ArrowRight, Box, ImageIcon, Sparkles, Star, Video } from "lucide-react";
import Link from "next/link";
import { AppCard, BannerCard, FeatureCard } from "@/components/explore/feature-card";
import { HeroPrompt } from "@/components/explore/hero-prompt";
import { Recent } from "@/components/explore/recent";
import { APPS, BANNERS, TILES } from "@/lib/features";
import { getDict } from "@/lib/i18n/server";

/** Portada con el estilo de la landing: video a todo lo ancho, lo nuevo, AI Influencer, apps y agentes. */
export default async function Explore() {
  const t = await getDict();
  const e = t.explore;
  return (
    <div className="flex flex-col gap-14 pb-4">
      <section className="px-4 pt-2">
        <div className="relative flex min-h-[460px] flex-col justify-center overflow-hidden rounded-2xl bg-black md:h-[min(68vh,620px)]">
          <video
            src="/art/explore/hero.mp4"
            poster="/art/explore/hero.jpg"
            autoPlay
            muted
            loop
            playsInline
            aria-hidden
            className="absolute inset-0 size-full object-cover object-[70%_50%]"
          />
          <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(11,11,11,.95)_0%,rgba(11,11,11,.8)_34%,rgba(11,11,11,.15)_66%,rgba(11,11,11,0)_100%)] max-md:bg-[linear-gradient(0deg,rgba(11,11,11,.95)_15%,rgba(11,11,11,.5)_100%)]" />
          <div className="relative px-6 py-12 md:px-12">
            <p className="mb-4 flex items-center gap-2 text-[15px] font-semibold">
              <Star className="size-4" /> {e.heroEyebrow}
            </p>
            <h1 className="title-tight text-[40px] leading-[0.98] tracking-[-0.045em] sm:text-[56px] lg:text-[72px]">
              {e.promoTitle1}
              <span className="mt-1 block tracking-[-0.035em] text-lime uppercase">{e.promoTitle2}</span>
            </h1>
            <p className="mt-5 max-w-[500px] text-[16px] leading-[1.55] text-fg-2 md:text-[17px]">{e.promoBody}</p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link href="/video" className="inline-flex h-11 items-center gap-2 rounded-md bg-white px-5 text-sm font-semibold text-ink transition-colors hover:bg-[#e7e7e7]">
                <Video className="size-4" /> {e.promoCta}
              </Link>
              <Link href="/image" className="inline-flex h-11 items-center gap-2 rounded-md border border-white/[0.06] bg-white/[0.08] px-5 text-sm font-semibold backdrop-blur-md transition-colors hover:bg-white/[0.14]">
                <ImageIcon className="size-4" /> {e.promoCtaImage}
              </Link>
              <Link href="/3d" className="inline-flex h-11 items-center gap-2 rounded-md border border-white/[0.06] bg-white/[0.08] px-5 text-sm font-semibold backdrop-blur-md transition-colors hover:bg-white/[0.14]">
                <Box className="size-4" /> {e.promoCta3d}
              </Link>
            </div>
          </div>
          <p className="absolute right-5 bottom-4 hidden items-center gap-2 text-[12.5px] font-medium text-fg-2 md:flex">
            <i className="inline-block size-1.5 rounded-full bg-white" />
            <b className="font-semibold text-fg">Seedance 2.5 Draft</b> · {e.heroCredit}
          </p>
        </div>
      </section>

      <section className="px-4">
        <div className="mb-6">
          <h2 className="title-tight text-[32px] md:text-[40px]">{e.newTitle}</h2>
          <p className="mt-1.5 text-[15px] text-fg-2">{e.newBody}</p>
        </div>
        <div className="hide-scrollbar flex snap-x gap-4 overflow-x-auto sm:grid sm:grid-cols-3 sm:overflow-visible">
          {BANNERS.map((f) => (
            <BannerCard key={f.href} f={f} />
          ))}
        </div>
        <div className="mt-4 grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
          {TILES.map((f) => (
            <FeatureCard key={f.href + f.icon} f={f} />
          ))}
        </div>
      </section>

      <section className="px-4">
        <Link href="/influencer" className="grain group relative flex min-h-[380px] items-center justify-center overflow-hidden rounded-2xl border border-line bg-surface-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/art/explore/influencer-left.webp" alt="" className="absolute inset-y-0 left-0 hidden h-full w-auto opacity-90 [mask-image:linear-gradient(to_right,black_55%,transparent)] md:block" />
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/art/explore/influencer-right.webp" alt="" className="absolute inset-y-0 right-0 hidden h-full w-auto opacity-90 [mask-image:linear-gradient(to_left,black_55%,transparent)] md:block" />
          <div className="relative flex flex-col items-center px-6 py-10 text-center">
            <span className="flex items-center gap-1.5 rounded-lg bg-lime/15 px-2.5 py-1 text-[13px] font-semibold text-lime">
              <Sparkles className="size-3.5" /> {e.influencerTag}
            </span>
            <p className="mt-4 font-mono text-[12px] tracking-[0.08em] text-fg-3 uppercase">{e.influencerKicker}</p>
            <p className="title-tight mt-1 text-[40px] md:text-[56px]">{e.influencerTitle1}</p>
            <p className="title-tight text-[40px] text-lime uppercase md:text-[56px]">{e.influencerTitle2}</p>
            <p className="mt-3 text-[17px] text-fg-3">{e.influencerBody}</p>
            <span className="mt-6 rounded-xl bg-lime px-5 py-3 text-[15px] font-semibold text-ink">{e.influencerCta}</span>
          </div>
        </Link>
      </section>

      <section className="px-4">
        <div className="mb-4 flex items-end justify-between gap-4">
          <div>
            <h2 className="title-tight text-[32px] md:text-[40px]">{e.appsTitle}</h2>
            <p className="mt-1.5 text-[15px] text-fg-2">{e.appsBody}</p>
          </div>
          <Link href="/presets?c=Apps" className="flex shrink-0 items-center gap-2 text-sm font-medium text-fg-2 hover:text-fg">
            {e.appsAll} <ArrowRight className="size-4" />
          </Link>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {APPS.map((f) => (
            <AppCard key={f.href} f={f} />
          ))}
        </div>
      </section>

      <section className="px-4">
        <div className="grain relative flex flex-col items-center overflow-hidden rounded-2xl border border-line bg-surface-2 px-6 py-12 text-center">
          <p className="title-tight text-[34px] md:text-[44px]">{e.promptTitle}</p>
          <p className="mt-2 max-w-xl text-[16px] text-fg-3">{e.heroBody}</p>
          <HeroPrompt />
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 px-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Link href="/mcp" className="grain group relative min-h-[340px] overflow-hidden rounded-2xl bg-surface-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/art/mcp.webp" alt="" className="absolute inset-0 size-full object-cover transition-transform duration-700 group-hover:scale-[1.02]" />
          <div className="absolute inset-0 bg-gradient-to-r from-black/75 via-black/35 to-transparent" />
          <div className="relative flex h-full flex-col justify-between p-8">
            <div>
              <p className="title-tight text-[40px] md:text-[52px]">{e.agentsTitle1}</p>
              <p className="title-tight text-[40px] text-lime uppercase md:text-[52px]">{e.agentsTitle2}</p>
            </div>
            <ul className="space-y-2 text-[16px] text-white/85">
              {e.agentsBullets.map((b) => (
                <li key={b}>✓ {b}</li>
              ))}
            </ul>
          </div>
        </Link>
        <Link
          href="/use-cases"
          className="flex flex-col justify-between gap-4 rounded-2xl border border-line bg-surface-2 p-8 hover:border-line-2 hover:bg-surface-3"
        >
          <div>
            <p className="title-tight text-[30px]">{e.useCasesTitle}</p>
            <p className="mt-2 text-[16px] text-fg-3">{e.useCasesBody}</p>
          </div>
          <span className="w-fit rounded-xl bg-lime px-4 py-2.5 text-sm font-semibold text-ink">{e.useCasesCta}</span>
        </Link>
      </section>

      <Recent />
    </div>
  );
}
