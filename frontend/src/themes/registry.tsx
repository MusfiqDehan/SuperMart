"use client";

import Link from "next/link";
import { ShoppingBag, User } from "lucide-react";
import { useStorefrontCartStore } from "@/stores/storefront-cart.store";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { Button } from "@/components/ui/button";
import { SuperMartLogo } from "@/components/brand/supermart-logo";
import { PwaInstallButton } from "@/components/pwa/install-prompt";
import { useStorefrontContext } from "@/components/storefront/storefront-shell";
import {
  CategoryList,
  ProductGrid,
  SearchBar,
} from "@/themes/shared/commerce-primitives";
import type {
  StorefrontCategory,
  StorefrontConfig,
  StorefrontProduct,
} from "@/themes/schema";

export interface ThemeHeaderProps {
  config: StorefrontConfig;
  categories: StorefrontCategory[];
}

export interface ThemeHomeProps {
  config: StorefrontConfig;
  categories: StorefrontCategory[];
  featured: StorefrontProduct[];
  newArrivals: StorefrontProduct[];
  bestSellers: StorefrontProduct[];
}

export interface ThemeFooterProps {
  config: StorefrontConfig;
}

export interface ThemeDefinition {
  key: StorefrontConfig["activeTheme"];
  name: string;
  category: string;
  description: string;
  Header: React.ComponentType<ThemeHeaderProps>;
  HomeBody: React.ComponentType<ThemeHomeProps>;
  Footer: React.ComponentType<ThemeFooterProps>;
}

function StorefrontInstallButton({ storeName }: { storeName: string }) {
  const { pwaInstallable, appReleases } = useStorefrontContext();
  return (
    <PwaInstallButton
      surface="storefront"
      appName={storeName}
      enabled={pwaInstallable}
      releases={appReleases?.storefront}
      variant="header"
    />
  );
}

/* ── 1. MODERN SUPERMARKET THEME ───────────────────────────────────────────── */
function SupermarketHeader({ config, categories }: ThemeHeaderProps) {
  const items = useStorefrontCartStore((s) => s.items);
  const openDrawer = useStorefrontCartStore((s) => s.openDrawer);
  const count = items.reduce((s, i) => s + i.quantity, 0);

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-card">
      <div className="bg-primary px-4 py-1.5 text-center text-xs font-medium text-primary-foreground">
        {config.tagline || "Fresh daily deliveries directly from our aisles"}
      </div>
      <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3 sm:px-6">
        <Link href="/" className="flex shrink-0 items-center">
          <SuperMartLogo name={config.storeName} logoUrl={config.logoUrl} size="sm" />
        </Link>

        <SearchBar className="hidden flex-1 md:flex" placeholder="Search groceries, produce, pantry..." />

        <div className="ml-auto flex items-center gap-2">
          <StorefrontInstallButton storeName={config.storeName} />
          <ThemeToggle />
          <Link href="/account/orders">
            <Button variant="ghost" size="icon" aria-label="Account">
              <User className="h-4 w-4" />
            </Button>
          </Link>
          <Button size="sm" onClick={openDrawer} className="gap-1.5">
            <ShoppingBag className="h-4 w-4" />
            <span>Cart ({count})</span>
          </Button>
        </div>
      </div>
      <div className="border-t border-border bg-background/80 px-4 py-2 sm:px-6">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4">
          <CategoryList categories={categories.slice(0, 10)} variant="pills" />
          <nav className="hidden shrink-0 items-center gap-4 text-xs font-medium lg:flex">
            {config.headerLinks.map((l) => (
              <Link key={l.href} href={l.href} className="text-muted-foreground hover:text-primary">
                {l.label}
              </Link>
            ))}
          </nav>
        </div>
      </div>
    </header>
  );
}

function SupermarketHome({ config, categories, featured, newArrivals, bestSellers }: ThemeHomeProps) {
  return (
    <div className="mx-auto max-w-7xl space-y-10 px-4 py-8 sm:px-6">
      {config.sections
        .filter((s) => s.enabled)
        .map((sec) => {
          if (sec.type === "hero") {
            return (
              <section
                key={sec.id}
                className="grid items-center gap-8 rounded-2xl border border-border bg-card p-6 sm:p-10 lg:grid-cols-12"
              >
                <div className="lg:col-span-7">
                  <span className="inline-block rounded-full bg-primary-soft px-3 py-1 text-xs font-semibold text-primary">
                    Fresh Aisles Online
                  </span>
                  <h1 className="mt-3 font-heading text-3xl font-extrabold tracking-tight sm:text-5xl">
                    {sec.title}
                  </h1>
                  <p className="mt-3 max-w-xl text-sm text-muted-foreground sm:text-base">
                    {sec.subtitle}
                  </p>
                  <div className="mt-6 flex flex-wrap gap-3">
                    <Link href={sec.ctaHref || "/products"}>
                      <Button size="lg">{sec.ctaLabel || "Shop Groceries"}</Button>
                    </Link>
                    <Link href="/store/order">
                      <Button size="lg" variant="outline">Track My Order</Button>
                    </Link>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3 lg:col-span-5">
                  <div className="rounded-xl bg-primary-soft p-4">
                    <p className="font-heading text-2xl font-bold text-primary">100%</p>
                    <p className="mt-1 text-xs text-foreground">Live warehouse inventory sync</p>
                  </div>
                  <div className="rounded-xl bg-surface-subtle p-4">
                    <p className="font-heading text-2xl font-bold text-foreground">Same-Day</p>
                    <p className="mt-1 text-xs text-muted-foreground">Express doorstep fulfillment</p>
                  </div>
                </div>
              </section>
            );
          }
          if (sec.type === "promo_strip") {
            return (
              <div
                key={sec.id}
                className="rounded-xl border border-primary/20 bg-primary-soft px-5 py-3 text-center text-xs font-semibold text-primary sm:text-sm"
              >
                {sec.title}
              </div>
            );
          }
          if (sec.type === "categories") {
            return (
              <section key={sec.id} className="space-y-4">
                <h2 className="font-heading text-xl font-bold">{sec.title || "Shop by Department"}</h2>
                <CategoryList categories={categories} variant="cards" />
              </section>
            );
          }
          if (sec.type === "featured_products") {
            return (
              <section key={sec.id} className="space-y-4">
                <div className="flex items-end justify-between">
                  <div>
                    <h2 className="font-heading text-xl font-bold">{sec.title || "Featured"}</h2>
                    {sec.subtitle ? <p className="text-xs text-muted-foreground">{sec.subtitle}</p> : null}
                  </div>
                  <Link href="/products" className="text-xs font-semibold text-primary hover:underline">
                    View All →
                  </Link>
                </div>
                <ProductGrid products={featured} currency={config.currency} variant="supermarket" />
              </section>
            );
          }
          if (sec.type === "new_arrivals") {
            return (
              <section key={sec.id} className="space-y-4">
                <h2 className="font-heading text-xl font-bold">{sec.title || "New Arrivals"}</h2>
                <ProductGrid products={newArrivals} currency={config.currency} variant="supermarket" />
              </section>
            );
          }
          if (sec.type === "best_sellers") {
            return (
              <section key={sec.id} className="space-y-4">
                <h2 className="font-heading text-xl font-bold">{sec.title || "Best Sellers"}</h2>
                <ProductGrid products={bestSellers} currency={config.currency} variant="supermarket" />
              </section>
            );
          }
          return null;
        })}
    </div>
  );
}

function SharedFooter({ config }: ThemeFooterProps) {
  return (
    <footer className="mt-16 border-t border-border bg-card">
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-3">
        <div>
          <p className="font-heading text-base font-bold text-foreground">{config.storeName}</p>
          <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{config.tagline}</p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-foreground">Navigation</p>
          <ul className="mt-3 space-y-2 text-xs text-muted-foreground">
            {config.footerLinks.map((l) => (
              <li key={l.href}>
                <Link href={l.href} className="hover:text-foreground">{l.label}</Link>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-foreground">Contact</p>
          <div className="mt-3 space-y-1 text-xs text-muted-foreground">
            {config.contactEmail ? <p>{config.contactEmail}</p> : null}
            {config.contactPhone ? <p>{config.contactPhone}</p> : null}
            {config.contactAddress ? <p>{config.contactAddress}</p> : null}
            <p className="pt-2">
              <Link href="/login" className="text-primary hover:underline">
                Staff Dashboard Login
              </Link>
            </p>
          </div>
        </div>
      </div>
    </footer>
  );
}

/* ── 2. MINIMAL COMMERCE THEME ─────────────────────────────────────────────── */
function MinimalHeader({ config }: ThemeHeaderProps) {
  const items = useStorefrontCartStore((s) => s.items);
  const openDrawer = useStorefrontCartStore((s) => s.openDrawer);
  const count = items.reduce((s, i) => s + i.quantity, 0);

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/95 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
        <nav className="hidden items-center gap-6 text-xs uppercase tracking-[0.18em] md:flex">
          {config.headerLinks.map((l) => (
            <Link key={l.href} href={l.href} className="text-muted-foreground hover:text-foreground">
              {l.label}
            </Link>
          ))}
        </nav>
        <Link href="/" className="inline-flex items-center">
          <SuperMartLogo
            name={config.storeName}
            logoUrl={config.logoUrl}
            size="sm"
            nameClassName="tracking-[0.14em] uppercase"
          />
        </Link>
        <div className="flex items-center gap-3 text-xs uppercase tracking-widest">
          <StorefrontInstallButton storeName={config.storeName} />
          <ThemeToggle />
          <Link href="/account/orders" className="hover:text-primary">Account</Link>
          <button type="button" onClick={openDrawer} className="font-semibold hover:text-primary">
            Bag ({count})
          </button>
        </div>
      </div>
    </header>
  );
}

function MinimalHome({ config, categories, featured, newArrivals }: ThemeHomeProps) {
  const hero = config.sections.find((s) => s.type === "hero" && s.enabled);
  return (
    <div className="mx-auto max-w-6xl space-y-20 px-6 py-16">
      {hero ? (
        <section className="grid items-end gap-10 border-b border-border pb-16 lg:grid-cols-12">
          <div className="lg:col-span-8">
            <p className="text-[11px] uppercase tracking-[0.25em] text-muted-foreground">
              {config.tagline}
            </p>
            <h1 className="mt-4 font-heading text-4xl font-semibold tracking-tight sm:text-6xl">
              {hero.title}
            </h1>
          </div>
          <div className="space-y-4 lg:col-span-4">
            <p className="text-sm leading-relaxed text-muted-foreground">{hero.subtitle}</p>
            <Link href={hero.ctaHref || "/products"} className="inline-block">
              <Button variant="outline" className="rounded-none border-foreground px-6 uppercase tracking-widest text-xs">
                {hero.ctaLabel || "Explore Catalog"}
              </Button>
            </Link>
          </div>
        </section>
      ) : null}

      <section className="space-y-8">
        <div className="flex items-center justify-between border-b border-border pb-3">
          <h2 className="text-xs font-semibold uppercase tracking-[0.2em]">Curated Selection</h2>
          <CategoryList categories={categories.slice(0, 6)} variant="pills" />
        </div>
        <ProductGrid products={featured} currency={config.currency} variant="minimal" />
      </section>

      {newArrivals.length > 0 ? (
        <section className="space-y-8">
          <h2 className="border-b border-border pb-3 text-xs font-semibold uppercase tracking-[0.2em]">
            Latest Additions
          </h2>
          <ProductGrid products={newArrivals} currency={config.currency} variant="minimal" />
        </section>
      ) : null}
    </div>
  );
}

/* ── 3. PREMIUM BOUTIQUE THEME ─────────────────────────────────────────────── */
function BoutiqueHeader({ config }: ThemeHeaderProps) {
  const items = useStorefrontCartStore((s) => s.items);
  const openDrawer = useStorefrontCartStore((s) => s.openDrawer);
  const count = items.reduce((s, i) => s + i.quantity, 0);

  return (
    <header className="border-b border-border bg-card">
      <div className="mx-auto max-w-7xl px-6 py-5">
        <div className="flex items-center justify-between">
          <div className="w-40 hidden sm:block">
            <SearchBar placeholder="Search collection..." />
          </div>
          <Link href="/" className="inline-flex items-center gap-2.5 text-left">
            <SuperMartLogo
              name={config.storeName}
              subtitle={config.tagline}
              logoUrl={config.logoUrl}
              size="md"
            />
          </Link>
          <div className="flex items-center justify-end gap-2 sm:w-52">
            <StorefrontInstallButton storeName={config.storeName} />
            <ThemeToggle />
            <Button variant="outline" size="sm" onClick={openDrawer} className="gap-1.5 rounded-full">
              <ShoppingBag className="h-3.5 w-3.5" /> {count}
            </Button>
          </div>
        </div>
        <nav className="mt-4 flex justify-center gap-6 border-t border-border/60 pt-3 text-xs font-medium">
          {config.headerLinks.map((l) => (
            <Link key={l.href} href={l.href} className="text-muted-foreground hover:text-primary">
              {l.label}
            </Link>
          ))}
          <Link href="/account/orders" className="text-muted-foreground hover:text-primary">
            My Account
          </Link>
        </nav>
      </div>
    </header>
  );
}

function BoutiqueHome({ config, categories, featured, bestSellers }: ThemeHomeProps) {
  const hero = config.sections.find((s) => s.type === "hero" && s.enabled);
  return (
    <div className="mx-auto max-w-7xl space-y-16 px-6 py-10">
      {hero ? (
        <section className="rounded-3xl border border-border bg-card px-8 py-16 text-center shadow-xs sm:px-16">
          <p className="text-xs font-semibold uppercase tracking-[0.28em] text-primary">
            Seasonal Reserve
          </p>
          <h1 className="mx-auto mt-4 max-w-3xl font-heading text-4xl font-bold tracking-tight sm:text-5xl">
            {hero.title}
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-sm text-muted-foreground sm:text-base">
            {hero.subtitle}
          </p>
          <div className="mt-8 flex justify-center gap-3">
            <Link href={hero.ctaHref || "/products"}>
              <Button size="lg" className="rounded-full px-8">
                {hero.ctaLabel || "Discover Collection"}
              </Button>
            </Link>
          </div>
        </section>
      ) : null}

      <section className="space-y-6">
        <h2 className="text-center font-heading text-2xl font-bold">Departments</h2>
        <CategoryList categories={categories} variant="cards" />
      </section>

      <section className="space-y-6">
        <h2 className="text-center font-heading text-2xl font-bold">Featured Reserve</h2>
        <ProductGrid products={featured} currency={config.currency} variant="boutique" />
      </section>

      {bestSellers.length > 0 ? (
        <section className="space-y-6">
          <h2 className="text-center font-heading text-2xl font-bold">House Favorites</h2>
          <ProductGrid products={bestSellers} currency={config.currency} variant="boutique" />
        </section>
      ) : null}
    </div>
  );
}

/* ── 4. GROCERY MARKETPLACE THEME ──────────────────────────────────────────── */
function MarketplaceHeader({ config }: ThemeHeaderProps) {
  const items = useStorefrontCartStore((s) => s.items);
  const openDrawer = useStorefrontCartStore((s) => s.openDrawer);
  const count = items.reduce((s, i) => s + i.quantity, 0);

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-card">
      <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3 sm:px-6">
        <Link href="/" className="inline-flex shrink-0 items-center">
          <SuperMartLogo
            name={config.storeName}
            logoUrl={config.logoUrl}
            size="sm"
            nameClassName="text-primary font-extrabold"
          />
        </Link>
        <SearchBar className="flex-1" placeholder="Search marketplace catalog, brands, deals..." />
        <div className="flex items-center gap-2">
          <StorefrontInstallButton storeName={config.storeName} />
          <ThemeToggle />
          <Link href="/account/orders">
            <Button variant="outline" size="sm">Account</Button>
          </Link>
          <Button size="sm" onClick={openDrawer} className="gap-1.5">
            <ShoppingBag className="h-4 w-4" /> {count}
          </Button>
        </div>
      </div>
    </header>
  );
}

function MarketplaceHome({ config, categories, featured, newArrivals, bestSellers }: ThemeHomeProps) {
  const hero = config.sections.find((s) => s.type === "hero" && s.enabled);
  return (
    <div className="mx-auto grid max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:grid-cols-12">
      <aside className="hidden rounded-xl border border-border bg-card p-4 lg:col-span-3 lg:block self-start sticky top-20">
        <p className="mb-3 text-xs font-bold uppercase tracking-wider text-muted-foreground">
          Departments
        </p>
        <CategoryList categories={categories} variant="sidebar" />
      </aside>

      <div className="space-y-8 lg:col-span-9">
        {hero ? (
          <section className="rounded-2xl border border-primary/20 bg-primary-soft p-6 sm:p-8">
            <h1 className="font-heading text-2xl font-bold text-foreground sm:text-4xl">
              {hero.title}
            </h1>
            <p className="mt-2 max-w-xl text-sm text-muted-foreground">{hero.subtitle}</p>
            <div className="mt-5">
              <Link href={hero.ctaHref || "/products"}>
                <Button>{hero.ctaLabel || "Browse Marketplace"}</Button>
              </Link>
            </div>
          </section>
        ) : null}

        <section className="space-y-4">
          <h2 className="font-heading text-lg font-bold">Featured Deals</h2>
          <ProductGrid products={featured} currency={config.currency} variant="marketplace" />
        </section>

        {newArrivals.length > 0 ? (
          <section className="space-y-4">
            <h2 className="font-heading text-lg font-bold">Just Arrived</h2>
            <ProductGrid products={newArrivals} currency={config.currency} variant="marketplace" />
          </section>
        ) : null}

        {bestSellers.length > 0 ? (
          <section className="space-y-4">
            <h2 className="font-heading text-lg font-bold">Top Rated Staples</h2>
            <ProductGrid products={bestSellers} currency={config.currency} variant="marketplace" />
          </section>
        ) : null}
      </div>
    </div>
  );
}

export const THEME_REGISTRY: Record<StorefrontConfig["activeTheme"], ThemeDefinition> = {
  supermarket: {
    key: "supermarket",
    name: "Modern Supermarket",
    category: "High-SKU Grocery",
    description: "Dense aisle rail, quick-add grocery grid, and promotional strips.",
    Header: SupermarketHeader,
    HomeBody: SupermarketHome,
    Footer: SharedFooter,
  },
  minimal: {
    key: "minimal",
    name: "Minimal Commerce",
    category: "Editorial Retail",
    description: "Generous whitespace, split typographic hero, and monochrome merchandising.",
    Header: MinimalHeader,
    HomeBody: MinimalHome,
    Footer: SharedFooter,
  },
  boutique: {
    key: "boutique",
    name: "Premium Boutique",
    category: "Artisan & Specialty",
    description: "Centered atelier header, framed showcase hero, and curated galleries.",
    Header: BoutiqueHeader,
    HomeBody: BoutiqueHome,
    Footer: SharedFooter,
  },
  marketplace: {
    key: "marketplace",
    name: "Grocery Marketplace",
    category: "Multi-Department Hub",
    description: "Persistent department sidebar, flash deal banner, and high-density discovery.",
    Header: MarketplaceHeader,
    HomeBody: MarketplaceHome,
    Footer: SharedFooter,
  },
};

export function getThemeDefinition(key: StorefrontConfig["activeTheme"]): ThemeDefinition {
  return THEME_REGISTRY[key] ?? THEME_REGISTRY.supermarket;
}
