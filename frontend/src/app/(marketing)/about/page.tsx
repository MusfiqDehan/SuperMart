import Link from "next/link";
import { ShieldCheck, Layers, Zap } from "lucide-react";

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-16 sm:px-6 lg:px-8">
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">
        About SuperMart
      </p>
      <h1 className="mt-3 font-heading text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
        Engineered for retail teams that cannot afford downtime or fragmented data.
      </h1>
      <p className="mt-5 text-lg leading-relaxed text-muted-foreground">
        SuperMart was designed from day one around a simple principle: physical grocery operations
        and digital storefronts should never run on disconnected systems. Every merchant on
        SuperMart runs inside an isolated PostgreSQL schema with unified inventory, real-time POS,
        customizable storefronts, and transparent subscription governance.
      </p>

      <div className="mt-14 grid gap-6 md:grid-cols-3">
        {[
          {
            icon: ShieldCheck,
            title: "Tenant Isolation First",
            body: "Schema-per-tenant databases, httpOnly cookie authentication, and 4-layer server-enforced RBAC.",
          },
          {
            icon: Layers,
            title: "Unified Commerce Core",
            body: "Products, stock levels, promotions, customers, and analytics stay consistent across POS and web.",
          },
          {
            icon: Zap,
            title: "Installable PWA Speed",
            body: "Built on Next.js App Router, Bun, and offline-resilient shopping carts for modern mobile networks.",
          },
        ].map((p) => {
          const Icon = p.icon;
          return (
            <div key={p.title} className="rounded-xl border border-border bg-card p-6">
              <Icon className="h-5 w-5 text-primary" />
              <h2 className="mt-4 font-heading text-lg font-semibold text-foreground">{p.title}</h2>
              <p className="mt-2 text-sm text-muted-foreground">{p.body}</p>
            </div>
          );
        })}
      </div>

      <div className="mt-14 rounded-2xl border border-border bg-card p-8">
        <h2 className="font-heading text-xl font-bold text-foreground">
          Want to see SuperMart in action?
        </h2>
        <p className="mt-2 text-sm text-muted-foreground">
          Talk with our engineering and onboarding specialists or launch a free trial immediately.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link
            href="/contact"
            className="inline-flex h-10 items-center rounded-lg border border-border bg-background px-5 text-sm font-semibold hover:bg-surface-subtle"
          >
            Contact Sales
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
