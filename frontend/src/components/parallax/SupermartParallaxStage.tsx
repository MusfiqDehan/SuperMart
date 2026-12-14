"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useTheme } from "next-themes";
import {
  ArrowRight,
  CheckCircle2,
  Compass,
  ExternalLink,
  Moon,
  Sparkles,
  Store,
  Sun,
  X,
} from "lucide-react";
import { SuperMartLogo } from "@/components/brand/supermart-logo";
import { ClaimStoreBar } from "@/components/parallax/claim-store-bar";
import { buildTenantOrigin } from "@/lib/tenant/host";
import { cn } from "@/lib/utils/cn";

interface ChapterDef {
  id: number;
  label: string;
  eyebrow: string;
  title: string;
  subtitle: string;
  highlights?: string[];
  ctaLabel: string;
  ctaHref: string;
  align: "center" | "left" | "right";
  dayScene: string;
  nightScene: string;
  midLayer?: string;
  nearLayer?: string;
  startP: number;
  endP: number;
}

// Symmetrical evenly-spaced chapter windows with smooth 0.065 overlap for consistent glides
const CHAPTERS: ChapterDef[] = [
  {
    id: 1,
    label: "Flagship",
    eyebrow: "MULTI-TENANT RETAIL & SUPERMARKET OS",
    title: "SUPERMART",
    subtitle:
      "Every aisle, warehouse, checkout lane, and online storefront unified inside your own isolated retail cloud.",
    ctaLabel: "Launch Your Store",
    ctaHref: "/register",
    align: "center",
    dayScene: "/layers/ch1-day.webp",
    nightScene: "/layers/ch1-night.webp",
    midLayer: "/layers/ch1-mid.webp",
    nearLayer: "/layers/ch1-near.webp",
    startP: 0,
    endP: 0.21,
  },
  {
    id: 2,
    label: "Catalog",
    eyebrow: "02 · PRODUCT & CATALOG INTELLIGENCE",
    title: "Every SKU, variant, and barcode in sync.",
    subtitle:
      "Run multi-variant catalogs, batch expiry tracking, and instant barcode/QR shelf-label printing with real-time storefront publishing.",
    highlights: ["Batch & Expiry Alerts", "Barcode & QR Labels", "Instant Variant Pricing"],
    ctaLabel: "Explore Capabilities",
    ctaHref: "/features",
    align: "left",
    dayScene: "/layers/ch2-day.webp",
    nightScene: "/layers/ch2-night.webp",
    startP: 0.145,
    endP: 0.375,
  },
  {
    id: 3,
    label: "Warehouses",
    eyebrow: "03 · MULTI-WAREHOUSE FULFILLMENT",
    title: "Stock transfers across every branch in seconds.",
    subtitle:
      "Monitor live inventory across stores and warehouses, dispatch inter-branch transfers, and automate purchase orders before shelves empty.",
    highlights: ["Branch-Scoped RBAC", "Inter-Branch Transfers", "Low-Stock WebSocket Alerts"],
    ctaLabel: "Retail Solutions",
    ctaHref: "/solutions",
    align: "right",
    dayScene: "/layers/ch3-day.webp",
    nightScene: "/layers/ch3-night.webp",
    startP: 0.31,
    endP: 0.54,
  },
  {
    id: 4,
    label: "Storefronts",
    eyebrow: "04 · LIVE 4-THEME STOREFRONT ENGINE",
    title: "Four distinct storefront themes. Your brand colors.",
    subtitle:
      "Switch between Modern Supermarket, Minimal Commerce, Premium Boutique, and Grocery Marketplace with custom domains, live draft previews, and your own logo.",
    highlights: ["4 Full Layouts", "Live Visual Builder", "Custom Domains & Branding"],
    ctaLabel: "Browse Themes",
    ctaHref: "/templates",
    align: "left",
    dayScene: "/layers/ch4-day.webp",
    nightScene: "/layers/ch4-night.webp",
    startP: 0.475,
    endP: 0.705,
  },
  {
    id: 5,
    label: "POS & Checkout",
    eyebrow: "05 · OMNICHANNEL POS & ONLINE CHECKOUT",
    title: "Counter checkout and online carts on one ledger.",
    subtitle:
      "Operate barcode-ready web POS terminals alongside SSLCommerz & COD online checkout, unified profit reporting, and offline cart sync.",
    highlights: ["Web POS & Shifts", "SSLCommerz + COD", "Offline PWA Cart Sync"],
    ctaLabel: "View Live Pricing",
    ctaHref: "/pricing",
    align: "right",
    dayScene: "/layers/ch5-day.webp",
    nightScene: "/layers/ch5-night.webp",
    midLayer: "/layers/ch5-mid.webp",
    startP: 0.64,
    endP: 0.87,
  },
  {
    id: 6,
    label: "Scale",
    eyebrow: "06 · BUILT FOR EVERY BRANCH YOU OPEN",
    title: "Open your flagship cloud store today.",
    subtitle:
      "Schema-per-tenant PostgreSQL isolation, real-time WebSocket operations, and installable PWA speed engineered for ambitious supermarkets and retail chains.",
    highlights: ["Isolated DB Schema", "Installable PWA", "99.9% Cloud Architecture"],
    ctaLabel: "Start Free Trial",
    ctaHref: "/register",
    align: "center",
    dayScene: "/layers/ch6-day.webp",
    nightScene: "/layers/ch6-night.webp",
    startP: 0.805,
    endP: 1.0,
  },
];

function clamp01(v: number) {
  return Math.max(0, Math.min(1, v));
}

function smoothstep(t: number) {
  const c = clamp01(t);
  return c * c * (3 - 2 * c);
}

function chapterOpacity(p: number, ch: ChapterDef, idx: number, total: number): number {
  const fade = 0.065;
  if (idx === 0) {
    if (p <= ch.endP - fade) return 1;
    if (p >= ch.endP) return 0;
    return smoothstep(1 - (p - (ch.endP - fade)) / fade);
  }
  if (idx === total - 1) {
    if (p <= ch.startP) return 0;
    if (p >= ch.startP + fade) return 1;
    return smoothstep((p - ch.startP) / fade);
  }
  if (p <= ch.startP || p >= ch.endP) return 0;
  if (p < ch.startP + fade) return smoothstep((p - ch.startP) / fade);
  if (p > ch.endP - fade) return smoothstep(1 - (p - (ch.endP - fade)) / fade);
  return 1;
}

export function SupermartParallaxStage() {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  const [progress, setProgress] = useState(0);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [forcedTheme, setForcedTheme] = useState<"light" | "dark" | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const stageRef = useRef<HTMLElement | null>(null);
  const demoStoreUrl = useMemo(() => buildTenantOrigin("demo"), []);

  useEffect(() => {
    setMounted(true);
    const params = new URLSearchParams(window.location.search);
    const themeParam = params.get("theme");
    if (themeParam === "light" || themeParam === "dark") {
      setForcedTheme(themeParam);
      setTheme(themeParam);
    }

    const rmQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    const isReduced = params.get("reducedMotion") === "1" || rmQuery.matches;
    setReducedMotion(isReduced);

    let targetP = 0;
    let smoothP = 0;

    const pParam = params.get("p");
    if (pParam !== null) {
      const parsed = clamp01(Number(pParam));
      if (Number.isFinite(parsed)) {
        targetP = parsed;
        smoothP = parsed;
        setProgress(parsed);
        const maxScroll = document.documentElement.scrollHeight - window.innerHeight;
        if (maxScroll > 0) {
          window.scrollTo({
            top: parsed * maxScroll,
            behavior: "instant" as ScrollBehavior,
          });
        }
      }
    }

    // Unified 60fps damped scroll inertia + GPU pointer parallax loop
    let targetX = 0;
    let targetY = 0;
    let curX = 0;
    let curY = 0;
    let rafId = 0;

    const tick = () => {
      rafId = 0;
      let needsNextFrame = false;

      // Damped scroll interpolation for butter-smooth cross-slide glide
      const pDiff = targetP - smoothP;
      if (isReduced || Math.abs(pDiff) < 0.00025) {
        if (smoothP !== targetP) {
          smoothP = targetP;
          setProgress(smoothP);
        }
      } else {
        smoothP += pDiff * 0.14;
        setProgress(smoothP);
        needsNextFrame = true;
      }

      // GPU-only pointer micro-parallax via CSS custom properties
      const xDiff = targetX - curX;
      const yDiff = targetY - curY;
      if (Math.abs(xDiff) > 0.001 || Math.abs(yDiff) > 0.001) {
        curX += xDiff * 0.085;
        curY += yDiff * 0.085;
        const el = stageRef.current;
        if (el) {
          el.style.setProperty("--px", curX.toFixed(4));
          el.style.setProperty("--py", curY.toFixed(4));
        }
        needsNextFrame = true;
      }

      if (needsNextFrame) {
        rafId = requestAnimationFrame(tick);
      }
    };

    const scheduleTick = () => {
      if (!rafId) rafId = requestAnimationFrame(tick);
    };

    const onScroll = () => {
      const maxScroll = Math.max(
        1,
        document.documentElement.scrollHeight - window.innerHeight
      );
      targetP = clamp01(window.scrollY / maxScroll);
      scheduleTick();
    };

    const onPointerMove = (e: PointerEvent) => {
      if (isReduced || e.pointerType === "touch") return;
      targetX = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 2;
      targetY = (e.clientY / Math.max(1, window.innerHeight) - 0.5) * 2;
      scheduleTick();
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("pointermove", onPointerMove);
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, [setTheme]);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (menuOpen && !dlg.open) dlg.showModal();
    if (!menuOpen && dlg.open) dlg.close();
  }, [menuOpen]);

  const isNight = useMemo(() => {
    if (forcedTheme) return forcedTheme === "dark";
    if (!mounted) return false;
    return resolvedTheme === "dark";
  }, [forcedTheme, mounted, resolvedTheme]);

  const activeChapterIdx = useMemo(() => {
    let best = 0;
    let bestWeight = -1;
    CHAPTERS.forEach((ch, idx) => {
      const w = chapterOpacity(progress, ch, idx, CHAPTERS.length);
      if (w > bestWeight) {
        bestWeight = w;
        best = idx;
      }
    });
    return best;
  }, [progress]);

  const jumpToChapter = (idx: number) => {
    const ch = CHAPTERS[idx];
    if (!ch) return;
    const targetP =
      idx === 0 ? 0 : idx === CHAPTERS.length - 1 ? 0.97 : (ch.startP + ch.endP) / 2;
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    window.scrollTo({
      top: targetP * maxScroll,
      behavior: reducedMotion ? "auto" : "smooth",
    });
  };

  const toggleLightSwitch = () => {
    setForcedTheme(null);
    setTheme(isNight ? "light" : "dark");
  };

  // Top corner header stays strictly hidden at p === 0 per nano-banana-parallax spec
  const showRevealedChrome = progress > 0.03;

  // Shared translucent frosted glass tokens for visual consistency across Day & Night
  const glassPillClass = isNight
    ? "border-white/15 bg-[#120e24]/52 text-[#f4f1fc] hover:bg-[#1a1433]/68 backdrop-blur-xl"
    : "border-white/55 bg-[#f4f2fa]/56 text-[#141124] hover:bg-white/74 backdrop-blur-xl";

  return (
    <div
      className={cn(
        "relative w-full select-none",
        isNight ? "bg-[#0d0b16] text-[#f4f1fc]" : "bg-[#e9e5f2] text-[#141124]"
      )}
    >
      {/* 640vh Scroll Track for silky chapter pacing */}
      <div className="h-[640vh] w-full" aria-hidden="true" />

      {/* Fixed Cinema Stage */}
      <main
        ref={stageRef}
        className="fixed inset-0 overflow-hidden"
        style={
          {
            "--px": 0,
            "--py": 0,
          } as React.CSSProperties
        }
        aria-label="SuperMart 2.5D Interactive Story"
      >
        {/* Shared 16:9 Overscan Viewport Plane Container */}
        <div
          className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 overflow-hidden"
          style={{
            width: "max(100vw, 177.78vh)",
            height: "max(100vh, 56.25vw)",
          }}
        >
          {CHAPTERS.map((ch, idx) => {
            const opacity = chapterOpacity(progress, ch, idx, CHAPTERS.length);
            const isNearActive = Math.abs(idx - activeChapterIdx) <= 1;
            // Keep current + adjacent slides GPU-decoded so crossfades never hitch
            if (opacity <= 0.002 && !isNearActive) return null;

            const span = Math.max(0.01, ch.endP - ch.startP);
            const localP = clamp01((progress - ch.startP) / span);
            const bgShiftY = reducedMotion ? 0 : (localP - 0.5) * -4.8;
            const bgScale = reducedMotion ? 1.04 : 1.055 + localP * 0.055;
            const midShiftY = reducedMotion ? 0 : (localP - 0.5) * -10.5;
            const nearShiftY = reducedMotion ? 0 : (localP - 0.5) * -16.5;
            const titleShiftY = reducedMotion ? 0 : localP * -15;
            const blurPx =
              reducedMotion || opacity > 0.9 ? 0 : Number(((1 - opacity) * 3.5).toFixed(2));

            return (
              <section
                key={ch.id}
                style={{
                  opacity,
                  visibility: opacity <= 0.002 ? "hidden" : "visible",
                  filter: blurPx > 0.15 ? `blur(${blurPx}px)` : "none",
                }}
                className="pointer-events-none absolute inset-0 will-change-[opacity]"
                aria-hidden={activeChapterIdx !== idx}
              >
                {/* z-scene: Background Environment Plate — balanced Day exposure (no white glare!) */}
                <div
                  className="absolute inset-0 will-change-transform"
                  style={{
                    transform: reducedMotion
                      ? `scale(${bgScale})`
                      : `translate3d(calc(var(--px) * -10px), calc(${bgShiftY}% + var(--py) * -7px), 0) scale(${bgScale})`,
                  }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={isNight ? ch.nightScene : ch.dayScene}
                    alt=""
                    className={cn(
                      "h-full w-full object-cover",
                      !isNight && "brightness-[0.91] contrast-[1.05] saturate-[1.06]"
                    )}
                    loading={idx <= 1 ? "eager" : "lazy"}
                    decoding={idx === 0 ? "sync" : "async"}
                    fetchPriority={idx === 0 ? "high" : "auto"}
                  />
                </div>

                {/* Soft Optical Atmosphere Scrim — rich natural Day light without blinding white fog */}
                <div
                  className="absolute inset-0"
                  style={{
                    background:
                      ch.align === "center"
                        ? isNight
                          ? "linear-gradient(180deg, rgba(13,11,22,0.68) 0%, rgba(13,11,22,0.28) 46%, rgba(13,11,22,0.78) 100%)"
                          : "linear-gradient(180deg, rgba(226,222,238,0.44) 0%, rgba(20,17,36,0.06) 46%, rgba(18,14,32,0.46) 100%)"
                        : ch.align === "left"
                        ? isNight
                          ? "linear-gradient(90deg, rgba(13,11,22,0.78) 0%, rgba(13,11,22,0.42) 48%, rgba(13,11,22,0.10) 80%)"
                          : "linear-gradient(90deg, rgba(22,18,38,0.34) 0%, rgba(22,18,38,0.10) 48%, rgba(22,18,38,0.0) 78%)"
                        : isNight
                        ? "linear-gradient(270deg, rgba(13,11,22,0.78) 0%, rgba(13,11,22,0.42) 48%, rgba(13,11,22,0.10) 80%)"
                        : "linear-gradient(270deg, rgba(22,18,38,0.34) 0%, rgba(22,18,38,0.10) 48%, rgba(22,18,38,0.0) 78%)",
                  }}
                />

                {/* Hero Chapter 1: Monumental Z-Sandwiched Title Behind Foreground Produce Cutouts */}
                {idx === 0 ? (
                  <div
                    className="absolute inset-0 flex flex-col items-center justify-start pt-[11vh] will-change-transform"
                    style={{
                      transform: reducedMotion
                        ? undefined
                        : `translate3d(calc(var(--px) * 14px), calc(${titleShiftY}% + var(--py) * 8px), 0)`,
                    }}
                  >
                    <p
                      className={cn(
                        "mb-2 inline-flex items-center gap-2 rounded-full border px-3.5 py-1 text-[11px] font-bold tracking-[0.22em] uppercase text-primary backdrop-blur-md",
                        isNight
                          ? "border-primary/35 bg-[#141028]/58"
                          : "border-white/60 bg-[#f4f2fa]/62"
                      )}
                    >
                      <Sparkles className="h-3 w-3" />
                      {ch.eyebrow}
                    </p>
                    <h1
                      className={cn(
                        "font-heading text-center font-extrabold tracking-[-0.045em] leading-none text-primary",
                        "text-[clamp(3.6rem,12.5vw,11.5rem)]",
                        isNight
                          ? "drop-shadow-[0_12px_34px_rgba(0,0,0,0.65)]"
                          : "drop-shadow-[0_6px_26px_rgba(255,255,255,0.72)]"
                      )}
                    >
                      {ch.title}
                    </h1>
                  </div>
                ) : null}

                {/* z-mid: Transparent Midground Cutout Layer */}
                {ch.midLayer ? (
                  <div
                    className="absolute inset-0 will-change-transform"
                    style={{
                      transform: reducedMotion
                        ? "scale(1.03)"
                        : `translate3d(calc(var(--px) * 24px), calc(${midShiftY}% + var(--py) * 14px), 0) scale(1.04)`,
                    }}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={ch.midLayer}
                      alt=""
                      className={cn(
                        "h-full w-full object-contain object-bottom",
                        !isNight && "brightness-[0.96] contrast-[1.03]"
                      )}
                      decoding="async"
                    />
                  </div>
                ) : null}

                {/* z-near: Fastest Near-Lens Foreground Framing Layer */}
                {ch.nearLayer ? (
                  <div
                    className="absolute inset-0 will-change-transform"
                    style={{
                      transform: reducedMotion
                        ? "scale(1.05)"
                        : `translate3d(calc(var(--px) * 38px), calc(${nearShiftY}% + var(--py) * 20px), 0) scale(1.06)`,
                    }}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={ch.nearLayer}
                      alt=""
                      className={cn(
                        "h-full w-full object-contain object-right-bottom",
                        !isNight && "brightness-[0.96] contrast-[1.03]"
                      )}
                      decoding="async"
                    />
                  </div>
                ) : null}
              </section>
            );
          })}
        </div>

        {/* Viewport-Pinned Frosted Glass Editorial Overlays & Hero Claim Bar */}
        {CHAPTERS.map((ch, idx) => {
          const opacity = chapterOpacity(progress, ch, idx, CHAPTERS.length);
          const isActive = activeChapterIdx === idx && opacity > 0.35;
          if (opacity <= 0.005) return null;

          if (idx === 0) {
            return (
              <div
                key={`copy-${ch.id}`}
                style={{
                  opacity,
                  transform: reducedMotion
                    ? undefined
                    : `translate3d(0, ${(1 - opacity) * 20}px, 0)`,
                }}
                className={cn(
                  "fixed inset-x-0 bottom-5 z-20 mx-auto flex max-w-3xl flex-col items-center gap-3 px-4 text-center sm:bottom-8 sm:px-6",
                  isActive ? "pointer-events-auto" : "pointer-events-none"
                )}
              >
                {/* Translucent Frosted Claim Your Store Bar */}
                <ClaimStoreBar isNight={isNight} />

                {/* Cohesive Translucent Glass Action Pills */}
                <div className="flex flex-wrap items-center justify-center gap-2">
                  <a
                    href={demoStoreUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex h-9 items-center gap-1.5 rounded-full border border-white/25 bg-primary/90 px-4 text-xs font-semibold text-primary-foreground shadow-sm backdrop-blur-md transition-colors hover:bg-primary"
                  >
                    <Store className="h-3.5 w-3.5" />
                    <span>View Demo Store</span>
                    <ExternalLink className="h-3 w-3 opacity-85" />
                  </a>
                  <Link
                    href="/pricing"
                    className={cn(
                      "inline-flex h-9 items-center rounded-full border px-4 text-xs font-semibold transition-colors",
                      glassPillClass
                    )}
                  >
                    Plans &amp; Pricing
                  </Link>
                  <Link
                    href="/login"
                    className={cn(
                      "inline-flex h-9 items-center rounded-full border px-4 text-xs font-semibold transition-colors",
                      glassPillClass
                    )}
                  >
                    Merchant Sign In
                  </Link>
                  <button
                    type="button"
                    onClick={toggleLightSwitch}
                    className={cn(
                      "inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full border px-3.5 text-xs font-semibold transition-colors text-primary",
                      glassPillClass
                    )}
                    aria-label="Toggle supermarket day and night lights"
                  >
                    {isNight ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
                    <span>{isNight ? "Lights On" : "After Hours"}</span>
                  </button>
                </div>

                <p className="text-[11px] font-semibold tracking-[0.22em] uppercase text-white/90 drop-shadow-[0_2px_8px_rgba(0,0,0,0.55)]">
                  Scroll to walk the aisles ↓
                </p>
              </div>
            );
          }

          // Smooth symmetrical card glide (enters gently upward, exits gently upward)
          const span = Math.max(0.01, ch.endP - ch.startP);
          const localP = clamp01((progress - ch.startP) / span);
          const cardDriftY = reducedMotion ? 0 : (0.5 - localP) * 26;

          return (
            <div
              key={`copy-${ch.id}`}
              style={{
                opacity,
                transform: reducedMotion
                  ? undefined
                  : `translate3d(calc(var(--px) * 6px), ${cardDriftY}px, 0)`,
              }}
              className={cn(
                "fixed inset-0 z-20 flex items-center px-6 sm:px-12 lg:px-20 will-change-transform",
                isActive ? "pointer-events-auto" : "pointer-events-none",
                ch.align === "center" && "justify-center text-center",
                ch.align === "left" && "justify-start text-left",
                ch.align === "right" && "justify-end text-left"
              )}
            >
              <div
                className={cn(
                  "max-w-xl rounded-2xl border p-6 sm:p-8 backdrop-blur-xl shadow-2xl",
                  isNight
                    ? "border-white/14 bg-[#110d22]/56 text-[#f4f1fc]"
                    : "border-white/60 bg-[#f4f2fa]/62 text-[#141124]"
                )}
              >
                <p className="text-xs font-bold tracking-[0.18em] uppercase text-primary">
                  {ch.eyebrow}
                </p>
                <h2 className="mt-3 font-heading text-3xl font-bold tracking-tight sm:text-4xl lg:text-[2.75rem] lg:leading-[1.1]">
                  {ch.title}
                </h2>
                <p
                  className={cn(
                    "mt-4 text-sm leading-relaxed sm:text-base",
                    isNight ? "text-[#d2cbe8]" : "text-[#312b4a]"
                  )}
                >
                  {ch.subtitle}
                </p>

                {ch.highlights && ch.highlights.length > 0 ? (
                  <div
                    className={cn(
                      "mt-5 flex flex-wrap gap-2",
                      ch.align === "center" && "justify-center"
                    )}
                  >
                    {ch.highlights.map((item) => (
                      <span
                        key={item}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium backdrop-blur-md",
                          isNight
                            ? "border-primary/30 bg-primary/18 text-[#e7e1fa]"
                            : "border-primary/25 bg-white/55 text-[#3b1c7a]"
                        )}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
                        {item}
                      </span>
                    ))}
                  </div>
                ) : null}

                <div
                  className={cn(
                    "mt-6 flex flex-wrap items-center gap-3",
                    ch.align === "center" && "justify-center"
                  )}
                >
                  <Link
                    href={ch.ctaHref}
                    className="group inline-flex h-10 items-center gap-2 rounded-lg border border-white/20 bg-primary/88 px-5 text-sm font-semibold text-primary-foreground shadow-sm backdrop-blur-md transition-all hover:bg-primary"
                  >
                    {ch.ctaLabel}
                    <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
                  </Link>
                  {idx === CHAPTERS.length - 1 ? (
                    <Link
                      href="/login"
                      className={cn(
                        "inline-flex h-10 items-center rounded-lg border px-5 text-sm font-semibold transition-colors",
                        glassPillClass
                      )}
                    >
                      Merchant Sign In
                    </Link>
                  ) : null}
                </div>
              </div>
            </div>
          );
        })}

        {/* Minimal Revealed Corner Header (Strictly hidden at p = 0) */}
        <header
          className={cn(
            "fixed inset-x-0 top-0 z-30 flex items-center justify-between px-5 py-4 transition-all duration-300 sm:px-8",
            showRevealedChrome
              ? "translate-y-0 opacity-100"
              : "pointer-events-none -translate-y-4 opacity-0"
          )}
        >
          <button
            type="button"
            onClick={() => jumpToChapter(0)}
            className={cn(
              "inline-flex cursor-pointer items-center rounded-full border px-3 py-1.5 transition-colors",
              glassPillClass
            )}
          >
            <SuperMartLogo name="SuperMart" size="xs" />
          </button>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleLightSwitch}
              className={cn(
                "inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full border px-3 text-xs font-semibold transition-colors text-primary",
                glassPillClass
              )}
              aria-label="Switch day and night theme"
            >
              {isNight ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              <span className="hidden sm:inline">{isNight ? "Daylight" : "Night Mode"}</span>
            </button>

            <a
              href={demoStoreUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={cn(
                "hidden h-9 items-center gap-1.5 rounded-full border px-3.5 text-xs font-semibold transition-colors sm:inline-flex",
                glassPillClass
              )}
            >
              <Store className="h-3.5 w-3.5 text-primary" />
              <span>View Demo Store</span>
            </a>

            <Link
              href="/register"
              className="hidden h-9 items-center gap-1.5 rounded-full border border-white/20 bg-primary/88 px-4 text-xs font-semibold text-primary-foreground shadow-sm backdrop-blur-md transition-colors hover:bg-primary sm:inline-flex"
            >
              Claim Store
            </Link>

            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              className={cn(
                "inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full border px-3.5 text-xs font-semibold transition-colors",
                glassPillClass
              )}
              aria-label="Open platform navigation"
            >
              <Compass className="h-3.5 w-3.5 text-primary" />
              <span>Explore</span>
            </button>
          </div>
        </header>

        {/* Right-Edge Chapter Scrub Rail */}
        <nav
          aria-label="Story chapters"
          className="fixed right-4 top-1/2 z-30 hidden -translate-y-1/2 flex-col gap-2.5 sm:flex"
        >
          {CHAPTERS.map((ch, idx) => (
            <button
              key={ch.id}
              type="button"
              onClick={() => jumpToChapter(idx)}
              className="group flex cursor-pointer items-center justify-end gap-2"
              aria-label={`Jump to chapter ${ch.id}: ${ch.label}`}
            >
              <span
                className={cn(
                  "rounded-md border px-2 py-0.5 text-[11px] font-semibold opacity-0 backdrop-blur-md transition-opacity group-hover:opacity-100",
                  glassPillClass
                )}
              >
                {ch.label}
              </span>
              <span
                className={cn(
                  "h-2.5 w-2.5 rounded-full border transition-all duration-300",
                  activeChapterIdx === idx
                    ? "scale-125 border-primary bg-primary shadow-[0_0_10px_var(--primary-glow)]"
                    : isNight
                    ? "border-white/45 bg-black/35"
                    : "border-[#141124]/45 bg-white/55"
                )}
              />
            </button>
          ))}
        </nav>

        {/* Native <dialog> Navigation & Portal Drawer */}
        <dialog
          ref={dialogRef}
          onCancel={() => setMenuOpen(false)}
          onClick={(e) => {
            if (e.target === dialogRef.current) setMenuOpen(false);
          }}
          className="m-auto w-full max-w-lg rounded-2xl border border-border bg-card/90 p-6 text-foreground shadow-xl backdrop-blur-xl backdrop:bg-black/45 backdrop:backdrop-blur-xs"
        >
          <div className="flex items-center justify-between border-b border-border pb-4">
            <SuperMartLogo name="SuperMart" subtitle="Multi-Tenant Retail OS" size="sm" />
            <button
              type="button"
              onClick={() => setMenuOpen(false)}
              className="cursor-pointer rounded-lg p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
              aria-label="Close navigation dialog"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-2">
            {[
              { href: "/features", label: "Capabilities" },
              { href: "/solutions", label: "Solutions" },
              { href: "/pricing", label: "Live Pricing" },
              { href: "/templates", label: "Storefront Themes" },
              { href: "/about", label: "About Us" },
              { href: "/blog", label: "Retail Journal" },
              { href: "/contact", label: "Contact Sales" },
              { href: "/platform/login", label: "Platform Admin" },
            ].map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMenuOpen(false)}
                className="rounded-xl border border-border bg-background/75 px-4 py-3 text-sm font-medium text-foreground transition-colors hover:border-primary/40 hover:bg-primary-soft/60"
              >
                {item.label}
              </Link>
            ))}
          </div>
          <div className="mt-5 flex flex-wrap items-center justify-between gap-2.5 border-t border-border pt-4">
            <a
              href={demoStoreUrl}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setMenuOpen(false)}
              className="inline-flex h-10 flex-1 items-center justify-center gap-1.5 rounded-lg border border-primary/30 bg-primary-soft/60 px-3 text-sm font-semibold text-primary hover:bg-primary-soft"
            >
              <Store className="h-4 w-4" />
              Demo Store
            </a>
            <Link
              href="/login"
              onClick={() => setMenuOpen(false)}
              className="inline-flex h-10 flex-1 items-center justify-center rounded-lg border border-border bg-background/80 px-3 text-sm font-semibold hover:bg-muted"
            >
              Merchant Sign In
            </Link>
            <Link
              href="/register"
              onClick={() => setMenuOpen(false)}
              className="inline-flex h-10 flex-1 items-center justify-center rounded-lg bg-primary px-3 text-sm font-semibold text-primary-foreground hover:bg-primary-hover"
            >
              Start Free Trial
            </Link>
          </div>
        </dialog>
      </main>
    </div>
  );
}
