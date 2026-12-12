import Link from "next/link";
import {
  BarChart3,
  Boxes,
  Building2,
  CreditCard,
  Globe,
  Layers,
  Palette,
  QrCode,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Users,
} from "lucide-react";

const CAPABILITY_GROUPS = [
  {
    category: "Catalog & Inventory Engine",
    headline: "Built for high-SKU grocery & multi-branch retail",
    description:
      "Manage thousands of variants, batch expiries, warehouse stock transfers, purchase orders, and barcode/QR shelf labels from a single schema-isolated database.",
    items: [
      {
        icon: Boxes,
        title: "Products, Variants & Attributes",
        detail: "Multi-variant SKUs, units, warranties, image galleries, and instant storefront publish toggles.",
      },
      {
        icon: Building2,
        title: "Multi-Warehouse & Branches",
        detail: "Branch-scoped stock levels, inter-warehouse transfer dispatch/receive workflows, and low-stock alerts.",
      },
      {
        icon: QrCode,
        title: "Barcode & Shelf-Label Studio",
        detail: "Assign barcodes, render print-ready label batches, and resolve public QR product lookup pages.",
      },
    ],
  },
  {
    category: "Omnichannel Selling",
    headline: "One inventory ledger for physical POS lanes and online storefronts",
    description:
      "Every counter sale and online checkout updates the same stock balances, customer records, and unified analytics reports in real time.",
    items: [
      {
        icon: ShoppingCart,
        title: "Web POS & Cash Registers",
        detail: "Keyboard & barcode scanner checkout, shift open/close balances, split payments, and configurable thermal receipts.",
      },
      {
        icon: Palette,
        title: "4 Live Storefront Themes + Visual Builder",
        detail: "Switch between Supermarket, Minimal, Boutique, and Marketplace layouts with draft/publish previews and CMS pages.",
      },
      {
        icon: Globe,
        title: "Subdomains & Verified Custom Domains",
        detail: "Instant *.supermart.musfiqdehan.com provisioning plus DNS TXT verified custom domains with automatic HTTPS.",
      },
    ],
  },
  {
    category: "Governance, Billing & Team Operations",
    headline: "Enterprise multi-tenancy without engineering overhead",
    description:
      "Control global feature availability, subscription entitlements, fine-grained RBAC permissions, and staff HR operations inside one platform.",
    items: [
      {
        icon: ShieldCheck,
        title: "4-Layer Feature & RBAC Governance",
        detail: "Global feature flags, subscription package entitlements, tenant overrides, and per-role view/edit/full matrices.",
      },
      {
        icon: CreditCard,
        title: "Subscriptions, Coupons & SSLCommerz",
        detail: "Automated plan upgrades, billing cycles, promotional coupons, and downloadable PDF invoices.",
      },
      {
        icon: Users,
        title: "Built-in HRM & Workforce Suite",
        detail: "Departments, shifts, attendance tracking, leave approvals with balance accounting, and monthly payroll.",
      },
    ],
  },
  {
    category: "Intelligence & Reliability",
    headline: "Live operations visibility with installable PWA resilience",
    description:
      "Real-time WebSocket notifications, unified CSV-exportable reports, and offline-capable customer shopping carts.",
    items: [
      {
        icon: BarChart3,
        title: "Unified POS + E-Commerce Analytics",
        detail: "Daily revenue series, product performance, inventory valuation, and one-click CSV exports.",
      },
      {
        icon: ShoppingBag,
        title: "Offline-Resilient Customer Carts",
        detail: "Installable PWA storefront that preserves shopper carts offline and reconciles stock/prices on reconnect.",
      },
      {
        icon: Layers,
        title: "PostgreSQL Schema-per-Tenant Isolation",
        detail: "Complete relational data isolation per merchant backed by Redis caching and Celery background jobs.",
      },
    ],
  },
];

export default function FeaturesPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">
          Platform Capabilities
        </p>
        <h1 className="mt-3 font-heading text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
          Everything a modern supermarket chain needs in one multi-tenant cloud.
        </h1>
        <p className="mt-4 text-lg text-muted-foreground">
          No fragmented plugins or fragile sync scripts. SuperMart runs your online storefronts,
          physical POS registers, warehouses, procurement, and HR on a single real-time API.
        </p>
      </div>

      <div className="mt-16 space-y-20">
        {CAPABILITY_GROUPS.map((group, gIdx) => (
          <section
            key={group.category}
            className="grid gap-10 border-t border-border pt-12 lg:grid-cols-12"
          >
            <div className="lg:col-span-4">
              <span className="font-mono text-xs font-semibold text-primary">
                0{gIdx + 1} · {group.category.toUpperCase()}
              </span>
              <h2 className="mt-2 font-heading text-2xl font-bold text-foreground">
                {group.headline}
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
                {group.description}
              </p>
            </div>
            <div className="grid gap-5 sm:grid-cols-3 lg:col-span-8">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.title}
                    className="rounded-xl border border-border bg-card p-6 transition-colors hover:border-primary/40"
                  >
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary-soft text-primary">
                      <Icon className="h-5 w-5" />
                    </div>
                    <h3 className="mt-4 font-heading text-base font-semibold text-foreground">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                      {item.detail}
                    </p>
                  </div>
                );
              })}
            </div>
          </section>
        ))}
      </div>

      <div className="mt-20 flex flex-col items-start justify-between gap-6 rounded-2xl border border-border bg-card p-8 sm:flex-row sm:items-center sm:p-10">
        <div>
          <h2 className="font-heading text-2xl font-bold text-foreground">
            Ready to evaluate SuperMart with your own store?
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Provision an isolated tenant subdomain in under 60 seconds.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            href="/pricing"
            className="inline-flex h-10 items-center rounded-lg border border-border bg-background px-5 text-sm font-semibold hover:bg-surface-subtle"
          >
            Compare Plans
          </Link>
          <Link
            href="/register"
            className="inline-flex h-10 items-center rounded-lg bg-primary px-5 text-sm font-semibold text-primary-foreground hover:bg-primary-hover"
          >
            Start Free Trial
          </Link>
        </div>
      </div>
    </div>
  );
}
