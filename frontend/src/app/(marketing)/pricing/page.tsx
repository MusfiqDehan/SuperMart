"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Check, HelpCircle } from "lucide-react";
import { subscriptionsApi } from "@/lib/api/modules/subscriptions.api";
import { queryKeys } from "@/lib/api/query-keys";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatMoney } from "@/lib/utils/format";

const FAQS = [
  {
    q: "How does multi-tenant isolation work?",
    a: "Every merchant tenant gets a dedicated PostgreSQL schema provisioned automatically on registration, ensuring strict relational isolation across products, orders, customers, and staff.",
  },
  {
    q: "Can I connect my own custom domain?",
    a: "Yes. Every tenant starts with an instant subdomain (yourstore.supermart.musfiqdehan.com) and can attach verified custom domains via DNS TXT verification from the dashboard.",
  },
  {
    q: "Can I switch storefront themes without losing products or orders?",
    a: "Yes. All four storefront themes share the same backend catalog, cart, and checkout contracts. You can preview drafts and publish theme changes anytime.",
  },
  {
    q: "How do plan upgrades and enterprise pricing work?",
    a: "Self-service plans upgrade immediately via SSLCommerz with automatic feature sync. Custom enterprise packages connect directly with our onboarding team.",
  },
];

export default function PricingPage() {
  const [cycle, setCycle] = useState<"monthly" | "yearly">("monthly");
  const { data, isLoading, isError } = useQuery({
    queryKey: queryKeys.public.packages,
    queryFn: () => subscriptionsApi.listPublicPackages(),
  });

  const packages = data?.items ?? [];

  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-3xl text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">
          Transparent Subscription Tiers
        </p>
        <h1 className="mt-3 font-heading text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
          Live plans powered directly by SuperMart Billing.
        </h1>
        <p className="mt-4 text-base text-muted-foreground">
          Start with an isolated tenant workspace and unlock warehouses, POS lanes, HRM, and custom
          storefronts as your retail operation grows.
        </p>

        <div className="mt-8 inline-flex items-center rounded-xl border border-border bg-card p-1">
          <button
            type="button"
            onClick={() => setCycle("monthly")}
            className={`rounded-lg px-4 py-2 text-sm font-medium transition-colors ${
              cycle === "monthly"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            Monthly billing
          </button>
          <button
            type="button"
            onClick={() => setCycle("yearly")}
            className={`rounded-lg px-4 py-2 text-sm font-medium transition-colors ${
              cycle === "yearly"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            Yearly billing
          </button>
        </div>
      </div>

      <div className="mt-12 grid gap-6 lg:grid-cols-3">
        {isLoading
          ? Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="rounded-2xl border border-border bg-card p-8 space-y-4">
                <Skeleton className="h-6 w-32" />
                <Skeleton className="h-10 w-40" />
                <Skeleton className="h-24 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ))
          : isError
          ? (
              <div className="col-span-full rounded-xl border border-border bg-card p-8 text-center">
                <p className="text-sm text-muted-foreground">
                  Unable to load live pricing packages right now. Please try refreshing.
                </p>
              </div>
            )
          : packages.map((pkg) => {
              const id = String(pkg.id ?? pkg.slug ?? "");
              const name = String(pkg.name ?? "Plan");
              const slug = String(pkg.slug ?? "");
              const description = String(pkg.description ?? "");
              const isContactSales =
                pkg.pricing_model === "custom" || pkg.is_self_service === false;
              const monthlyPrice = Number(pkg.price_monthly ?? pkg.monthly_price ?? 0);
              const yearlyPrice = Number(pkg.price_yearly ?? pkg.yearly_price ?? monthlyPrice * 10);
              const currency = String(pkg.currency ?? "USD");
              const price = cycle === "yearly" ? yearlyPrice : monthlyPrice;
              const features = Array.isArray(pkg.features)
                ? pkg.features
                : Array.isArray(pkg.feature_keys)
                ? pkg.feature_keys
                : [];
              const limits = (pkg.limits as Record<string, unknown> | undefined) ?? {};
              const isFeatured = slug.includes("advance") || slug.includes("pro") || Boolean(pkg.is_popular);

              return (
                <div
                  key={id}
                  className={`flex flex-col justify-between rounded-2xl border bg-card p-8 ${
                    isFeatured ? "border-primary ring-1 ring-primary/30" : "border-border"
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <h2 className="font-heading text-xl font-bold text-foreground">{name}</h2>
                      {isFeatured ? <Badge variant="success">Popular</Badge> : null}
                    </div>
                    {description ? (
                      <p className="mt-2 text-sm text-muted-foreground">{description}</p>
                    ) : null}

                    <div className="mt-6">
                      {isContactSales ? (
                        <p className="font-heading text-3xl font-bold text-foreground">
                          Custom pricing
                        </p>
                      ) : (
                        <div className="flex items-baseline gap-1">
                          <span className="font-heading text-4xl font-bold tabular-nums text-foreground">
                            {formatMoney(price, currency)}
                          </span>
                          <span className="text-sm text-muted-foreground">
                            /{cycle === "yearly" ? "year" : "month"}
                          </span>
                        </div>
                      )}
                    </div>

                    <div className="mt-6 space-y-2 border-t border-border pt-6 text-sm">
                      {Object.entries(limits).slice(0, 4).map(([k, v]) => (
                        <div key={k} className="flex items-center justify-between text-muted-foreground">
                          <span className="capitalize">{k.replace(/_/g, " ")}</span>
                          <span className="font-medium text-foreground">
                            {v === -1 || v === null ? "Unlimited" : String(v)}
                          </span>
                        </div>
                      ))}
                    </div>

                    {features.length > 0 ? (
                      <ul className="mt-6 space-y-2.5 border-t border-border pt-6">
                        {features.slice(0, 10).map((f, idx) => {
                          const label =
                            typeof f === "string"
                              ? f
                              : String((f as Record<string, unknown>).name ?? (f as Record<string, unknown>).key ?? "");
                          return (
                            <li key={`${label}-${idx}`} className="flex items-start gap-2 text-sm text-foreground">
                              <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                              <span className="capitalize">{label.replace(/[._]/g, " ")}</span>
                            </li>
                          );
                        })}
                        {features.length > 10 ? (
                          <li className="text-xs text-muted-foreground">
                            + {features.length - 10} additional platform capabilities
                          </li>
                        ) : null}
                      </ul>
                    ) : null}
                  </div>

                  <div className="mt-8">
                    {isContactSales ? (
                      <Link href={`/contact?plan=${encodeURIComponent(slug || name)}`}>
                        <Button variant="outline" className="w-full">
                          Contact Sales
                        </Button>
                      </Link>
                    ) : (
                      <Link href={`/register?plan=${encodeURIComponent(slug || id)}`}>
                        <Button variant={isFeatured ? "default" : "outline"} className="w-full">
                          Get Started with {name}
                        </Button>
                      </Link>
                    )}
                  </div>
                </div>
              );
            })}
      </div>

      {/* FAQ Section */}
      <section className="mt-24 border-t border-border pt-16">
        <div className="flex items-center gap-2 text-primary">
          <HelpCircle className="h-5 w-5" />
          <span className="text-xs font-semibold uppercase tracking-[0.2em]">FAQ</span>
        </div>
        <h2 className="mt-2 font-heading text-3xl font-bold text-foreground">
          Common questions about billing & multi-tenancy
        </h2>
        <div className="mt-8 grid gap-6 md:grid-cols-2">
          {FAQS.map((item) => (
            <div key={item.q} className="rounded-xl border border-border bg-card p-6">
              <h3 className="font-heading text-base font-semibold text-foreground">{item.q}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{item.a}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
