export const BLOG_POSTS = [
  {
    slug: "schema-per-tenant-retail-architecture",
    category: "Architecture",
    date: "2026-11-18",
    readTime: "6 min read",
    title: "Why Schema-per-Tenant Matters for Multi-Branch Supermarket SaaS",
    excerpt:
      "How relational PostgreSQL schema isolation protects merchant catalogs, financial ledgers, and POS throughput as you scale past hundreds of stores.",
    body: [
      "Shared-table multi-tenancy often starts fast, but grocery retail generates high-frequency stock adjustments, POS receipts, and online checkout events that quickly turn shared indexes into a noisy-neighbor bottleneck.",
      "With schema-per-tenant isolation powered by django-tenants, every merchant receives clean schema boundaries, straightforward per-tenant backups, and zero accidental cross-tenant query leaks.",
      "Paired with host-based resolution across subdomains and verified custom domains, both storefront shoppers and staff dashboards stay strictly scoped to their tenant.",
    ],
  },
  {
    slug: "unifying-pos-lanes-and-online-storefronts",
    category: "Omnichannel",
    date: "2026-11-04",
    readTime: "5 min read",
    title: "Unifying Counter POS and Online Grocery Carts on One Inventory Ledger",
    excerpt:
      "Eliminate overselling during peak weekend hours by sharing real-time stock levels, coupons, and customer history across web and counter checkout.",
    body: [
      "When a physical store runs a separate POS database from its online storefront, weekend rush hours inevitably trigger out-of-stock refunds and frustrated shoppers.",
      "SuperMart shares the exact same Product, StockLevel, and Promotion models between the Web POS terminal and customer storefront APIs.",
      "Combined with idempotent offline cart reconciliation, shoppers can browse on unstable mobile networks while inventory integrity stays strictly enforced server-side.",
    ],
  },
  {
    slug: "designing-four-distinct-storefront-themes",
    category: "Design Systems",
    date: "2026-10-21",
    readTime: "4 min read",
    title: "Designing Four Real Storefront Architectures Without Duplicating Business Logic",
    excerpt:
      "How a typed theme registry separates visual merchandising from cart, pricing, and checkout contracts.",
    body: [
      "Many storefront builders merely swap primary hex colors across the same card grid. High-SKU supermarkets and curated specialty boutiques have fundamentally different merchandising needs.",
      "SuperMart separates shared commerce primitives (ProductCard, CartDrawer, ProductFilters, CheckoutSummary) from four distinct layout engines: Modern Supermarket, Minimal Commerce, Premium Boutique, and Grocery Marketplace.",
      "Tenants can edit sections in draft mode with live Desktop/Tablet/Mobile previews and publish atomically when ready.",
    ],
  },
];
