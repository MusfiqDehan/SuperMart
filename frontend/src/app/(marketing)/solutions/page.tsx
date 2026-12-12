import Link from "next/link";
import { ArrowRight, Building2, CheckCircle2, ShoppingBasket, Sparkles, Store } from "lucide-react";

const SOLUTIONS = [
  {
    icon: ShoppingBasket,
    segment: "Supermarkets & Hypermarkets",
    title: "High-volume grocery lanes with batch & expiry control",
    summary:
      "Handle thousands of perishable SKUs across aisles, fast barcode POS scanning, automated low-stock alerts, and same-day online grocery delivery.",
    highlights: [
      "Expired & low-stock proactive queues",
      "Fast keyboard & scanner POS checkout",
      "Modern Supermarket & Grocery Marketplace themes",
      "Branch-level cash registers & shift reconciliation",
    ],
  },
  {
    icon: Building2,
    segment: "Multi-Branch Retail Chains",
    title: "Centralized headquarters with branch-scoped autonomy",
    summary:
      "Provision separate warehouses and retail branches with stock transfer requests, supplier purchase orders, and role-based branch permissions.",
    highlights: [
      "Inter-warehouse transfer dispatch & goods receipt",
      "Consolidated multi-branch P&L and sales reports",
      "Branch-scoped HRM, shifts, attendance & payroll",
      "Custom role permissions per department",
    ],
  },
  {
    icon: Sparkles,
    segment: "Specialty & Boutique Grocers",
    title: "Editorial storefronts with zero-code customization",
    summary:
      "Showcase artisan goods, organic produce, and curated bundles using our Minimal Commerce and Premium Boutique storefront engines.",
    highlights: [
      "Live Desktop/Tablet/Mobile visual storefront editor",
      "Draft & publish workflow with custom CMS pages",
      "Verified custom domains with automatic SSL",
      "Gift vouchers, promo campaigns & customer wishlists",
    ],
  },
  {
    icon: Store,
    segment: "Franchise & SaaS Operators",
    title: "Operate hundreds of isolated merchant tenants centrally",
    summary:
      "Manage tenant lifecycles, subscription tiers, feature flag overrides, platform billing coupons, and audit trails from one Platform Owner console.",
    highlights: [
      "PostgreSQL schema-per-tenant isolation",
      "Granular global & per-tenant feature flags",
      "MRR analytics, plan limits & SSLCommerz billing",
      "Full platform audit log & custom domain DNS verification",
    ],
  },
];

export default function SolutionsPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">
          Industry Solutions
        </p>
        <h1 className="mt-3 font-heading text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
          Tailored for every retail operating model.
        </h1>
        <p className="mt-4 text-lg text-muted-foreground">
          Whether you run a single neighborhood organic market or a nationwide franchise network,
          SuperMart adapts its modules and storefronts to your subscription and workflow.
        </p>
      </div>

      <div className="mt-14 grid gap-6 md:grid-cols-2">
        {SOLUTIONS.map((sol) => {
          const Icon = sol.icon;
          return (
            <article
              key={sol.segment}
              className="flex flex-col justify-between rounded-2xl border border-border bg-card p-8"
            >
              <div>
                <div className="flex items-center gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary-soft text-primary">
                    <Icon className="h-5 w-5" />
                  </span>
                  <span className="text-xs font-semibold uppercase tracking-wider text-primary">
                    {sol.segment}
                  </span>
                </div>
                <h2 className="mt-4 font-heading text-2xl font-bold text-foreground">
                  {sol.title}
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
                  {sol.summary}
                </p>
                <ul className="mt-6 space-y-2.5">
                  {sol.highlights.map((item) => (
                    <li key={item} className="flex items-start gap-2.5 text-sm text-foreground">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="mt-8 border-t border-border pt-5">
                <Link
                  href="/register"
                  className="inline-flex items-center gap-2 text-sm font-semibold text-primary hover:underline"
                >
                  Start with this setup
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}
