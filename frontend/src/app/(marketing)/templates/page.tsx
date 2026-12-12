"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Check, LayoutGrid, Sparkles } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

const FALLBACK_THEMES = [
  {
    key: "supermarket",
    name: "Modern Supermarket",
    category: "High-SKU Grocery",
    description:
      "Dense category rail, prominent aisle search bar, weekly deal strips, and 4–5 column quick-add product grids.",
    highlights: ["Sticky aisle category bar", "Express +/- quantity stepper on cards", "Deal countdown strips"],
    accent: "#15803d",
  },
  {
    key: "minimal",
    name: "Minimal Commerce",
    category: "Editorial Retail",
    description:
      "Generous whitespace, crisp hairline borders, split hero typography, and high-contrast monochrome merchandising.",
    highlights: ["Editorial 3-column gallery grid", "Focused slide-out filters", "Clean typographic product specs"],
    accent: "#141917",
  },
  {
    key: "boutique",
    name: "Premium Boutique",
    category: "Artisan & Specialty",
    description:
      "Full-bleed visual storytelling hero, curated lookbook collections, serif display accents, and tactile card framing.",
    highlights: ["Full-bleed seasonal showcase", "Curated collection ribbons", "Gallery-first product details"],
    accent: "#854d0e",
  },
  {
    key: "marketplace",
    name: "Grocery Marketplace",
    category: "Multi-Department Hub",
    description:
      "Department mega-menu, faceted brand/price sidebar, flash-deal carousels, and high-density discovery rails.",
    highlights: ["Persistent faceted filter sidebar", "Department quick-tiles", "Multi-brand featured rows"],
    accent: "#0f766e",
  },
];

export default function TemplatesPage() {
  const [selected, setSelected] = useState("supermarket");
  const { data } = useQuery({
    queryKey: queryKeys.ecommerce.themes,
    queryFn: () => storefrontApi.listThemes(),
  });

  const themes =
    data?.items && data.items.length > 0
      ? data.items.map((t) => {
          const fallback =
            FALLBACK_THEMES.find((f) => f.key === String(t.key)) ?? FALLBACK_THEMES[0]!;
          return {
            key: String(t.key ?? fallback.key),
            name: String(t.name ?? fallback.name),
            category: String(t.category ?? fallback.category),
            description: String(t.description ?? fallback.description),
            highlights: fallback.highlights,
            accent: fallback.accent,
          };
        })
      : FALLBACK_THEMES;

  const current = themes.find((t) => t.key === selected) ?? themes[0]!;

  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">
          Storefront Engine
        </p>
        <h1 className="mt-3 font-heading text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
          Four real storefront architectures — one unified commerce API.
        </h1>
        <p className="mt-4 text-lg text-muted-foreground">
          Each theme changes layout structure, header navigation, product merchandising, and detail
          composition while running on your live inventory, cart, and checkout backend.
        </p>
      </div>

      <div className="mt-10 flex flex-wrap gap-2">
        {themes.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setSelected(t.key)}
            className={`inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium transition-colors ${
              selected === t.key
                ? "border-primary bg-primary-soft text-primary"
                : "border-border bg-card text-foreground hover:bg-surface-subtle"
            }`}
          >
            <LayoutGrid className="h-4 w-4" />
            {t.name}
          </button>
        ))}
      </div>

      {/* Live Structural Wireframe Preview */}
      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        <div className="lg:col-span-7 rounded-2xl border border-border bg-card p-6">
          <div className="flex items-center justify-between border-b border-border pb-4">
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full bg-danger/70" />
              <span className="h-2.5 w-2.5 rounded-full bg-warning/70" />
              <span className="h-2.5 w-2.5 rounded-full bg-success/70" />
              <span className="ml-2 font-mono text-xs text-muted-foreground">
                yourstore.supermart.musfiqdehan.com · theme={current.key}
              </span>
            </div>
            <Badge variant="outline">{current.category}</Badge>
          </div>

          <div className="mt-5 rounded-xl border border-border bg-background p-5">
            {/* Simulated distinct architectural composition per theme */}
            {current.key === "supermarket" ? (
              <div className="space-y-4">
                <div className="flex items-center justify-between rounded-lg bg-primary px-4 py-2.5 text-xs font-semibold text-primary-foreground">
                  <span>Fresh Market · All Departments</span>
                  <span>Search 8,400+ Groceries · Cart (3)</span>
                </div>
                <div className="grid grid-cols-5 gap-2">
                  {["Produce", "Dairy", "Bakery", "Pantry", "Beverages"].map((c) => (
                    <div key={c} className="rounded-md border border-border bg-card py-2 text-center text-[11px] font-medium">
                      {c}
                    </div>
                  ))}
                </div>
                <div className="grid grid-cols-4 gap-3">
                  {Array.from({ length: 4 }).map((_, i) => (
                    <div key={i} className="rounded-lg border border-border bg-card p-3">
                      <div className="h-16 rounded bg-surface-subtle" />
                      <div className="mt-2 h-2.5 w-3/4 rounded bg-muted" />
                      <div className="mt-2 flex items-center justify-between">
                        <span className="text-[11px] font-bold text-primary">$4.90</span>
                        <span className="rounded bg-primary px-1.5 py-0.5 text-[10px] text-primary-foreground">+ Add</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : current.key === "minimal" ? (
              <div className="space-y-6">
                <div className="flex items-center justify-between border-b border-border pb-3 text-xs uppercase tracking-[0.2em]">
                  <span className="font-bold">ATELIER GOODS</span>
                  <span>Shop · Journal · Bag (1)</span>
                </div>
                <div className="grid grid-cols-2 items-center gap-6 py-4">
                  <div>
                    <p className="text-[10px] uppercase tracking-[0.22em] text-muted-foreground">Autumn Pantry</p>
                    <p className="mt-2 font-heading text-xl font-semibold">Everyday essentials, distilled.</p>
                  </div>
                  <div className="h-28 rounded-lg bg-surface-subtle" />
                </div>
                <div className="grid grid-cols-3 gap-4">
                  {Array.from({ length: 3 }).map((_, i) => (
                    <div key={i} className="space-y-2">
                      <div className="h-20 rounded bg-surface-subtle" />
                      <div className="h-2 w-2/3 rounded bg-muted" />
                    </div>
                  ))}
                </div>
              </div>
            ) : current.key === "boutique" ? (
              <div className="space-y-5">
                <div className="rounded-xl bg-surface-subtle p-6 text-center">
                  <p className="text-[10px] uppercase tracking-[0.25em] text-primary">Curated Reserve</p>
                  <p className="mt-1 font-heading text-2xl font-bold">Artisan Harvest Collection</p>
                </div>
                <div className="grid grid-cols-3 gap-4">
                  {Array.from({ length: 3 }).map((_, i) => (
                    <div key={i} className="rounded-xl border border-border bg-card p-3 text-center">
                      <div className="h-20 rounded-lg bg-surface-subtle" />
                      <p className="mt-2 text-xs font-medium">Small-Batch Olive Oil</p>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-12 gap-4">
                <div className="col-span-3 space-y-2 rounded-lg border border-border bg-card p-3 text-[11px]">
                  <p className="font-semibold">Departments</p>
                  <p className="text-muted-foreground">Fresh Produce</p>
                  <p className="text-muted-foreground">Organic Dairy</p>
                  <p className="text-muted-foreground">Bulk Grains</p>
                  <p className="text-muted-foreground">Household</p>
                </div>
                <div className="col-span-9 space-y-3">
                  <div className="rounded-lg bg-primary-soft px-3 py-2 text-xs font-semibold text-primary">
                    Flash Deals · Up to 25% Off Weekly Staples
                  </div>
                  <div className="grid grid-cols-3 gap-3">
                    {Array.from({ length: 3 }).map((_, i) => (
                      <div key={i} className="rounded-lg border border-border bg-card p-3">
                        <div className="h-16 rounded bg-surface-subtle" />
                        <div className="mt-2 h-2.5 w-3/4 rounded bg-muted" />
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-2xl border border-border bg-card p-8 lg:col-span-5">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-primary-soft px-3 py-1 text-xs font-semibold text-primary">
              <Sparkles className="h-3.5 w-3.5" />
              {current.category}
            </div>
            <h2 className="mt-4 font-heading text-2xl font-bold text-foreground">
              {current.name}
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
              {current.description}
            </p>
            <ul className="mt-6 space-y-2.5">
              {current.highlights.map((h) => (
                <li key={h} className="flex items-center gap-2.5 text-sm text-foreground">
                  <Check className="h-4 w-4 text-primary" />
                  {h}
                </li>
              ))}
            </ul>
          </div>

          <div className="mt-8 space-y-3 border-t border-border pt-6">
            <Link href="/register">
              <Button className="w-full gap-2">
                Launch with {current.name}
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <p className="text-center text-xs text-muted-foreground">
              Customize branding, colors, sections, and menus anytime inside the visual builder.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
