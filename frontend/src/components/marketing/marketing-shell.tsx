"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ExternalLink, Menu, Store, X } from "lucide-react";
import { SuperMartLogo } from "@/components/brand/supermart-logo";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { Button } from "@/components/ui/button";
import { buildTenantOrigin } from "@/lib/tenant/host";
import { cn } from "@/lib/utils/cn";

const NAV_LINKS = [
  { href: "/features", label: "Features" },
  { href: "/solutions", label: "Solutions" },
  { href: "/pricing", label: "Pricing" },
  { href: "/templates", label: "Templates" },
  { href: "/blog", label: "Blog" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
];

export function MarketingShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const demoStoreUrl = buildTenantOrigin("demo");

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <header className="sticky top-0 z-40 border-b border-border/80 bg-background/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center">
            <SuperMartLogo name="SuperMart" size="md" />
          </Link>

          <nav className="hidden items-center gap-1 md:flex" aria-label="Primary">
            {NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  pathname === item.href || pathname.startsWith(`${item.href}/`)
                    ? "bg-primary-soft text-primary"
                    : "text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
                )}
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="hidden items-center gap-2 md:flex">
            <ThemeToggle />
            <a href={demoStoreUrl} target="_blank" rel="noopener noreferrer">
              <Button variant="outline" size="sm" className="gap-1.5">
                <Store className="h-3.5 w-3.5 text-primary" />
                View Demo Store
                <ExternalLink className="h-3 w-3 opacity-70" />
              </Button>
            </a>
            <Link href="/login">
              <Button variant="ghost" size="sm">
                Sign in
              </Button>
            </Link>
            <Link href="/register">
              <Button size="sm">Start Free Trial</Button>
            </Link>
          </div>

          <div className="flex items-center gap-2 md:hidden">
            <ThemeToggle />
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border bg-card text-foreground"
              aria-label="Toggle menu"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {mobileOpen ? (
          <div className="border-t border-border bg-card px-4 py-4 md:hidden">
            <div className="flex flex-col gap-1">
              {NAV_LINKS.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={cn(
                    "rounded-lg px-3 py-2.5 text-sm font-medium",
                    pathname === item.href
                      ? "bg-primary-soft text-primary"
                      : "text-foreground hover:bg-surface-subtle"
                  )}
                >
                  {item.label}
                </Link>
              ))}
              <div className="mt-3 grid grid-cols-2 gap-2 border-t border-border pt-3">
                <a
                  href={demoStoreUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={() => setMobileOpen(false)}
                  className="col-span-2"
                >
                  <Button variant="outline" className="w-full gap-1.5">
                    <Store className="h-4 w-4 text-primary" />
                    View Demo Store
                  </Button>
                </a>
                <Link href="/login" onClick={() => setMobileOpen(false)}>
                  <Button variant="outline" className="w-full">
                    Sign in
                  </Button>
                </Link>
                <Link href="/register" onClick={() => setMobileOpen(false)}>
                  <Button className="w-full">Start Trial</Button>
                </Link>
              </div>
            </div>
          </div>
        ) : null}
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-border bg-card">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="grid gap-8 md:grid-cols-4">
            <div className="space-y-3">
              <Link href="/" className="inline-flex items-center">
                <SuperMartLogo name="SuperMart" size="sm" />
              </Link>
              <p className="text-sm leading-relaxed text-muted-foreground">
                Multi-tenant retail operating system uniting storefronts, multi-warehouse inventory,
                web POS, and billing under isolated schemas.
              </p>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-foreground">
                Platform
              </h3>
              <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
                <li><Link href="/features" className="hover:text-foreground">Capabilities</Link></li>
                <li><Link href="/solutions" className="hover:text-foreground">Retail Solutions</Link></li>
                <li><Link href="/templates" className="hover:text-foreground">Storefront Themes</Link></li>
                <li><Link href="/pricing" className="hover:text-foreground">Plans & Pricing</Link></li>
              </ul>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-foreground">
                Company
              </h3>
              <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
                <li><Link href="/about" className="hover:text-foreground">About SuperMart</Link></li>
                <li><Link href="/blog" className="hover:text-foreground">Retail Journal</Link></li>
                <li><Link href="/contact" className="hover:text-foreground">Talk to Sales</Link></li>
              </ul>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-foreground">
                Portals
              </h3>
              <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
                <li><a href={demoStoreUrl} target="_blank" rel="noopener noreferrer" className="hover:text-foreground">View Demo Store</a></li>
                <li><Link href="/login" className="hover:text-foreground">Merchant Sign In</Link></li>
                <li><Link href="/register" className="hover:text-foreground">Launch New Store</Link></li>
                <li><Link href="/platform/login" className="hover:text-foreground">Platform Admin</Link></li>
              </ul>
            </div>
          </div>
          <div className="mt-10 flex flex-col items-center justify-between gap-4 border-t border-border pt-6 text-xs text-muted-foreground sm:flex-row">
            <p>© {new Date().getFullYear()} SuperMart Commerce Systems. All rights reserved.</p>
            <p>Schema-isolated multi-tenant retail infrastructure.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
