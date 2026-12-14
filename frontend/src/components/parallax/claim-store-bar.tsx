"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, CheckCircle2, Loader2, Sparkles, XCircle } from "lucide-react";
import { tenantsApi, type SubdomainCheckResult } from "@/lib/api/modules/tenants.api";
import { SuperMartMark } from "@/components/brand/supermart-logo";
import { cn } from "@/lib/utils/cn";

const PLACEHOLDER_SHOPS = [
  "freshmart",
  "kamal-bazaar",
  "urban-grocer",
  "organic-hub",
  "metro-supermarket",
];

function slugifyShop(raw: string): string {
  return raw
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
}

export function ClaimStoreBar({ isNight }: { isNight: boolean }) {
  const router = useRouter();
  const [input, setInput] = useState("");
  const [placeholderIdx, setPlaceholderIdx] = useState(0);
  const [checking, setChecking] = useState(false);
  const [checkResult, setCheckResult] = useState<SubdomainCheckResult | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const rootDomain =
    process.env.NEXT_PUBLIC_ROOT_DOMAIN || "supermart.musfiqdehan.com";
  const slug = useMemo(() => slugifyShop(input), [input]);

  // Rotate inspiring shop examples in placeholder
  useEffect(() => {
    const id = window.setInterval(() => {
      setPlaceholderIdx((i) => (i + 1) % PLACEHOLDER_SHOPS.length);
    }, 2800);
    return () => window.clearInterval(id);
  }, []);

  // Debounced live subdomain availability check
  useEffect(() => {
    abortRef.current?.abort();
    if (!slug || slug.length < 3) {
      setCheckResult(null);
      setChecking(false);
      return;
    }

    setChecking(true);
    const timer = window.setTimeout(() => {
      const controller = new AbortController();
      abortRef.current = controller;
      tenantsApi
        .checkSubdomain(slug, controller.signal)
        .then((res) => {
          setCheckResult(res);
          setChecking(false);
        })
        .catch(() => {
          if (!controller.signal.aborted) {
            setChecking(false);
          }
        });
    }, 320);

    return () => {
      window.clearTimeout(timer);
    };
  }, [slug]);

  function handleClaim(e: React.FormEvent) {
    e.preventDefault();
    const params = new URLSearchParams();
    if (input.trim()) params.set("company", input.trim());
    if (slug.length >= 3) params.set("subdomain", slug);
    const qs = params.toString();
    router.push(qs ? `/register?${qs}` : "/register");
  }

  return (
    <div className="w-full max-w-2xl">
      {/* Translucent Glass Rim with Subtle Animated Primary Shimmer */}
      <div
        className="animate-brand-shimmer rounded-2xl p-[1.5px] shadow-2xl transition-transform duration-300 hover:scale-[1.008]"
        style={{
          backgroundImage: isNight
            ? "linear-gradient(120deg, color-mix(in srgb, var(--primary) 75%, transparent), rgba(255,255,255,0.22), color-mix(in srgb, var(--primary) 65%, transparent))"
            : "linear-gradient(120deg, color-mix(in srgb, var(--primary) 65%, transparent), rgba(255,255,255,0.75), color-mix(in srgb, var(--primary) 55%, transparent))",
          boxShadow: "0 20px 50px -14px var(--primary-glow)",
        }}
      >
        <form
          onSubmit={handleClaim}
          className={cn(
            "rounded-[14.5px] p-2.5 sm:p-3 backdrop-blur-xl transition-colors",
            isNight
              ? "bg-[#110d21]/56 text-[#f4f1fc]"
              : "bg-[#f4f2fa]/58 text-[#141124]"
          )}
        >
          {/* Top micro-eyebrow */}
          <div className="mb-2 flex items-center justify-between gap-2 px-1.5 text-[11px] font-semibold">
            <span className="inline-flex items-center gap-1.5 text-primary">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Claim your store, shop, or supermarket cloud in 60 seconds</span>
            </span>
            <span
              className={cn(
                "hidden sm:inline font-mono text-[10px]",
                isNight ? "text-[#cfc8e6]" : "text-[#3d3756]"
              )}
            >
              14-day free trial · No credit card
            </span>
          </div>

          {/* Input + Domain Suffix + Primary CTA */}
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div
              className={cn(
                "flex min-w-0 flex-1 items-center gap-2 rounded-xl border px-3 py-2 backdrop-blur-md transition-all focus-within:ring-2 focus-within:ring-primary/45",
                isNight
                  ? "border-white/15 bg-[#191430]/58"
                  : "border-white/65 bg-white/55"
              )}
            >
              <SuperMartMark size="xs" title="SuperMart" />
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                aria-label="Enter your store, business, or shop name"
                placeholder={`Try "${PLACEHOLDER_SHOPS[placeholderIdx]}"`}
                className={cn(
                  "min-w-0 flex-1 bg-transparent text-sm font-medium outline-none placeholder:transition-opacity",
                  isNight
                    ? "text-[#f4f1fc] placeholder:text-[#aba3c7]"
                    : "text-[#141124] placeholder:text-[#554e70]"
                )}
              />
              <span
                className={cn(
                  "hidden shrink-0 rounded-md border px-2 py-0.5 font-mono text-[11px] backdrop-blur-xs sm:inline-block",
                  isNight
                    ? "border-white/10 bg-white/10 text-[#dcd6f2]"
                    : "border-primary/20 bg-primary/10 text-primary"
                )}
              >
                .{rootDomain}
              </span>
            </div>

            <button
              type="submit"
              className="group inline-flex h-11 shrink-0 cursor-pointer items-center justify-center gap-2 rounded-xl border border-white/20 bg-primary/88 px-5 text-sm font-semibold text-primary-foreground shadow-sm backdrop-blur-md transition-all hover:bg-primary active:scale-[0.98]"
            >
              <span>Claim Your Store</span>
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            </button>
          </div>

          {/* Live Availability Status Row */}
          {slug.length > 0 ? (
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 px-1.5 text-xs">
              <span
                className={cn(
                  "font-mono truncate",
                  isNight ? "text-[#dcd6f2]" : "text-[#2c2644]"
                )}
              >
                https://<strong className="text-primary">{slug}</strong>.{rootDomain}
              </span>
              {slug.length < 3 ? (
                <span className={cn("text-[11px]", isNight ? "text-[#bdb6d4]" : "text-[#494362]")}>
                  Type at least 3 characters to check availability
                </span>
              ) : checking ? (
                <span className={cn("inline-flex items-center gap-1 text-[11px]", isNight ? "text-[#bdb6d4]" : "text-[#494362]")}>
                  <Loader2 className="h-3 w-3 animate-spin" /> Checking availability...
                </span>
              ) : checkResult ? (
                checkResult.available ? (
                  <span className="inline-flex items-center gap-1 rounded-full border border-success/25 bg-success/15 px-2.5 py-0.5 text-[11px] font-semibold text-success backdrop-blur-xs">
                    <CheckCircle2 className="h-3 w-3" /> Available — claim it now!
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full border border-destructive/25 bg-destructive/15 px-2.5 py-0.5 text-[11px] font-semibold text-destructive backdrop-blur-xs">
                    <XCircle className="h-3 w-3" /> {checkResult.reason || "Already claimed"}
                  </span>
                )
              ) : null}
            </div>
          ) : null}
        </form>
      </div>
    </div>
  );
}
