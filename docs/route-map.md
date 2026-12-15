# SuperMart — Frontend Route Map

All routes are partitioned by incoming `Host` in `frontend/src/proxy.ts`.

---

## 1. Platform Website (Apex: `supermart.musfiqdehan.com` / `localhost:3002`)

| Route | Internal App Path | Render Mode | Auth | Description & Data Source |
|---|---|---|---|---|
| `/` | `(marketing)/page.tsx` | RSC + Client Stage | Public | Pure 6-chapter Day/Night 4K `nano-banana-parallax` 2.5D supermarket cinema stage with minimal corner header & `<dialog>` navigation/quick-preview |
| `/features` | `(marketing)/features/page.tsx` | Static RSC | Public | Deep interactive feature showcases (Catalog, Inventory, Multi-Warehouse, Orders, POS, Storefront Builder, Analytics, Billing, RBAC, HRM) |
| `/solutions` | `(marketing)/solutions/page.tsx` | Static RSC | Public | Vertical playbooks (Supermarkets, Grocery Chains, Specialty Boutiques, Multi-Branch Wholesale) |
| `/pricing` | `(marketing)/pricing/page.tsx` | Dynamic RSC | Public | Live plans & feature comparison matrix from `GET /api/v1/billing/public/packages/` + FAQ |
| `/templates` | `(marketing)/templates/page.tsx` | RSC + Client Preview | Public | Interactive gallery of all 4 working Storefront Themes (`supermarket`, `minimal`, `boutique`, `marketplace`) with viewport switcher |
| `/about` | `(marketing)/about/page.tsx` | Static RSC | Public | Company story, architecture principles, reliability & security overview |
| `/contact` | `(marketing)/contact/page.tsx` | RSC + Client Form | Public | Enterprise sales & contact lead form posting to `POST /api/v1/tenancy/public/contact/` |
| `/blog` | `(marketing)/blog/page.tsx` | Static RSC | Public | Retail & commerce engineering editorial index |
| `/blog/[slug]` | `(marketing)/blog/[slug]/page.tsx` | Static RSC | Public | Individual editorial article |
| `/login` | `(marketing)/login/page.tsx` | Client Form | Public | Tenant workspace login (subdomain + email + password → `/_auth/handoff`) + link to Platform Admin login |
| `/register` | `(marketing)/register/page.tsx` | Client Form | Public | Self-service tenant signup (`POST /api/v1/tenancy/register/`) with live self-service plan selector |
| `/forgot-password` | `(marketing)/forgot-password/page.tsx` | Client Form | Public | Tenant & platform password reset request |
| `/setup-password` | `(marketing)/setup-password/page.tsx` | Client Form | Public | Token validation (`tokens/validate/`) & initial password setup / reset confirm (`password/setup/`) |
| `/invite/platform` | `(marketing)/invite/platform/page.tsx` | Client Form | Public | Platform operator invitation validation & acceptance |
| `/invite/tenant` | `(marketing)/invite/tenant/page.tsx` | Client Form | Public | Tenant employee invitation validation & acceptance |

---

## 2. Platform Administration (Apex: `supermart.musfiqdehan.com/platform/*`)

All routes under `/platform/*` (except `/platform/login`) require authenticated `PlatformUser` (`supermart_platform_access` cookie) and check module permissions via `GET /api/v1/platform-owner/me/permissions/`.

| Route | Required Module Permission | Description |
|---|---|---|
| `/platform/login` | Public | Platform operator sign-in (`POST /api/v1/platform-owner/auth/login/`) |
| `/platform/dashboard` | `platform.dashboard:view` | KPI overview, MRR/ARR, tenant growth, subscription distribution, recent activity, live WS alerts |
| `/platform/tenants` | `platform.tenants:view` | Searchable, filterable, sortable tenant directory, create/invite tenant, quick activate/suspend |
| `/platform/tenants/[tenantId]` | `platform.tenants:view` | Tenant detail: profile, lifecycle actions, plan & subscription, feature overrides, domains, admins, usage, activity |
| `/platform/subscriptions` | `platform.subscriptions:view` | All tenant subscriptions, status filters, activate/suspend/cancel, trial extensions |
| `/platform/plans` | `platform.packages:view` | Software products + subscription plans CRUD, limits, pricing, feature assignments |
| `/platform/features` | `platform.features:view` | Global feature catalog & registry overview |
| `/platform/feature-management` | `platform.features:view` | Centralized feature control table (global toggle, plan matrix, tenant overrides, dependencies, usage, bulk ops, change history) |
| `/platform/users` | `platform.platform_users:view` | Platform operators directory, role assignment, deactivate/reactivate, pending invitations |
| `/platform/roles` | `platform.platform_users:view` | Platform roles CRUD (`superadmin`, `platform_manager`, `support_agent`, custom roles) |
| `/platform/permissions` | `platform.platform_users:view` | Interactive Platform Role × Module permission matrix (`none`, `view`, `edit`, `full`) |
| `/platform/billing` | `platform.billing:view` | Cross-tenant subscription invoices, aggregate revenue stats, manual status updates, PDF downloads |
| `/platform/payments` | `platform.billing:view` | Payment transaction ledger & reconciliation |
| `/platform/coupons` | `platform.billing:view` | Platform SaaS subscription coupons CRUD & usage tracking |
| `/platform/analytics` | `platform.dashboard:view` | Deep platform analytics: MRR trend, churn/conversion, tenant growth, plan mix |
| `/platform/notifications` | Platform Auth | Persistent notification center + Web Push subscription management |
| `/platform/audit-logs` | `platform.audit_logs:view` | Filterable, searchable audit log table + JSON event detail drawer |
| `/platform/settings` | `platform.settings:view` | Platform timezone, language, default currency, conversion rates, custom domains toggle, branding colors |
| `/platform/integrations` | `platform.billing:view` | Payment gateway configuration (`sslcommerz`, credentials, sandbox toggle) & inbound contact inquiries |

---

## 3. Tenant Administration (Tenant Host: `*.supermart.musfiqdehan.com/dashboard/*` & custom domains)

Internally rewritten by `proxy.ts` to `/_tenant/admin/*`. Every route checks the 4-layer authorization model (`GET /api/v1/access/me/` + `GET /api/v1/access/navigation/`): Global Feature → Plan Entitlement → Tenant Override → User Role Permission Level.

| Route | Required Feature / Permission | Description |
|---|---|---|
| `/login` | Public (Tenant Host) | Direct tenant staff login on tenant subdomain/custom domain |
| `/_auth/handoff` | One-time Redis code | Server Route Handler exchanging apex login handoff code for tenant `httpOnly` cookies |
| `/dashboard` & `/dashboard/overview` | `dashboard:view` | Unified POS + E-commerce KPIs, sales trend chart, top products, recent orders, low-stock & pending action alerts |
| `/dashboard/products` | `products:view` | Cursor-paginated product table, filters, sorting, search, quick publish/featured toggles, delete confirmation |
| `/dashboard/products/new` & `/dashboard/products/[id]` | `products:edit` | Full reusable product form: pricing, tax/discount, SKU/barcode generator, image gallery upload, variants, expiry, storefront flags |
| `/dashboard/categories` | `products:view` | Hierarchical categories & subcategories CRUD |
| `/dashboard/brands` | `products:view` | Brands CRUD |
| `/dashboard/attributes` | `products:view` | Variant attributes, units (`/dashboard/units`), and warranties (`/dashboard/warranties`) management |
| `/dashboard/inventory` | `inventory:view` | Stock levels by branch/warehouse, stock adjustments, stock transfers (approve/partial/ship/receive), stock requests, replenishment options, stock ledger, low-stock & expired alerts |
| `/dashboard/warehouses` | `warehouses:view` | Warehouses CRUD, central flag, warehouse manager assignment |
| `/dashboard/branches` | `branches:view` | Multi-branch CRUD, branch summary metrics, branch manager assignment, homepage visibility |
| `/dashboard/procurement` | `inventory:view` | Suppliers CRUD, Purchase Orders lifecycle (`draft` → `sent` → `received`/`cancelled`), Goods Receipts |
| `/dashboard/labels` | `barcodes:view` or `qrcodes:view` | Product packages, label presets, scan profiles, bulk barcode assign, label preview & batch PNG print |
| `/dashboard/orders` & `/dashboard/orders/[id]` | `ecommerce_orders:view` / `pos_orders:view` | Unified order management with Online & POS tabs: status transitions, timeline, customer/shipping/payment info, cancel/stock release, printable & PDF invoices |
| `/dashboard/pos` | `pos:edit` | Web POS terminal: barcode scan, category filters, split tenders, coupons/vouchers/loyalty, cash register open/in/out, receipt preview/print & receipt designer config |
| `/dashboard/customers` & `/dashboard/customers/[id]` | `customers:view` / `ecommerce_customers:view` | Customer directory (POS + Storefront accounts), loyalty points, purchase history, carts/wishlists/reviews moderation |
| `/dashboard/coupons` | `pos:view` / `coupons:view` | Store coupons CRUD & live validation tester |
| `/dashboard/discounts` | `pos:view` / `discounts:view` | Promotional campaigns (`percentage`, `fixed_amount`, `buy_x_get_y`) & gift vouchers CRUD |
| `/dashboard/shipping` | `storefront:view` | Delivery methods (`standard`, `express`, `pickup`), flat/threshold fees, branch fulfillment config |
| `/dashboard/payments` | `permissions:edit` / Admin | Tenant payment gateway credentials (`sslcommerz`, sandbox/live) & POS payment methods |
| `/dashboard/reports` | `sales_report:view` / `dashboard:view` | Filterable sales, revenue, product, inventory, customer & order reports with CSV export |
| `/dashboard/analytics` | `dashboard:view` | Interactive Recharts analytics comparing POS vs E-commerce channels & period growth |
| `/dashboard/hrm` | `employees:view` (HRM keys) | Tabbed HRM suite: Employees, Departments, Designations, Shifts, Attendance, Leaves & Balances, Holidays, Salary & Payslips |
| `/dashboard/staff` | `permissions:view` / `branch_manager` | Tenant staff directory, employee invitations (send/revoke), deactivate/reactivate |
| `/dashboard/roles` | `permissions:edit` / Admin | System & custom roles CRUD + plan capacity indicator |
| `/dashboard/permissions` | `permissions:edit` / Admin | Interactive Role × Feature permission level matrix & user-role branch/warehouse scoping |
| `/dashboard/storefront` | `storefront:view` | **Live Visual Storefront Editor**: Desktop/Tablet/Mobile iframe preview, section ordering/visibility, content/banner editing, save draft, reset draft, publish |
| `/dashboard/storefront/themes` | `storefront:view` | 4-theme gallery (`Modern Supermarket`, `Minimal Commerce`, `Premium Boutique`, `Grocery Marketplace`) with live preview & apply |
| `/dashboard/storefront/pages` | `storefront:view` | Custom CMS pages CRUD (About, Privacy, Terms, FAQ, custom landing pages) |
| `/dashboard/storefront/navigation` | `storefront:view` | Header & footer navigation menu builder |
| `/dashboard/storefront/branding` | `general_settings:edit` / `website_settings:edit` | Store logo, favicon, hero image, colors, typography, social links, contact info |
| `/dashboard/domains` | Tenant Admin | Subdomain overview + custom domain add, DNS TXT/CNAME instructions, verify trigger, primary toggle, delete |
| `/dashboard/subscription` | Tenant Admin | Current plan summary, effective limits & usage meters, plan upgrade/switch (SSLCommerz + platform coupons), invoice history & PDF downloads |
| `/dashboard/notifications` | Tenant Auth | Real-time notification feed & Web Push subscription toggle |
| `/dashboard/settings` | `general_settings:edit` | General store settings, POS config (tax, currency, loyalty), receipt settings & printer devices, personal profile & password |

---

## 4. Customer Storefront (Tenant Host: `*.supermart.musfiqdehan.com/*` & custom domains)

Internally rewritten by `proxy.ts` to `/_tenant/storefront/*`. Dynamically renders the tenant's active theme (`published_config`, or `draft_config` when `?preview=draft` is authorized).

| Route | Render Mode | SEO / Metadata | Description |
|---|---|---|---|
| `/` | Dynamic RSC | Tenant OG + JSON-LD `Store` | Theme-rendered storefront homepage (announcement, hero, banners, categories, featured, best sellers, new arrivals, promos, reviews, footer) |
| `/products` | Dynamic RSC + Client Filters | Canonical + Category OG | Product discovery: search, category/brand/price/attribute filters, sorting, cursor pagination |
| `/products/[slug]` | Dynamic RSC | Product OG + JSON-LD `Product` | Theme-styled PDP: image gallery, variants, stock badge, quantity, add to cart, wishlist, verified reviews, related products |
| `/cart` | Client + Offline IDB | `noindex` | Full cart page (syncs with CartDrawer), quantity +/-, remove, coupon code, tax/delivery summary, offline queue banner |
| `/checkout` | Client | `noindex` | Multi-step checkout: customer info, saved/new shipping address, delivery method, payment method (COD / SSLCommerz), idempotent submit |
| `/store/order` | Dynamic RSC + Client | `noindex` | Order confirmation, payment status (`confirmed`, `pending_payment`, `failed`, `cancelled`, `expired`), live timeline, PDF invoice download |
| `/pages/[slug]` | Dynamic RSC | Page OG | Tenant-authored custom storefront CMS page |
| `/scan/[code]` | Dynamic RSC | `noindex` | Public QR/barcode product info lookup (`GET /api/v1/inventory/public/scan/<code>/`) |
| `/account/login`, `/account/register`, `/account/forgot-password` | Client | `noindex` | Storefront customer authentication (merges guest cart on login/register) |
| `/account`, `/account/profile` | Client | `noindex` | Customer profile edit & password change |
| `/account/addresses` | Client | `noindex` | Saved shipping addresses CRUD |
| `/account/orders` & `/account/orders/[id]` | Client | `noindex` | Customer order history, detail timeline, invoice PDF, verified review submission |
| `/account/wishlist` | Client | `noindex` | Saved wishlist with quick add-to-cart & remove |
| `/manifest.webmanifest`, `/sitemap.xml`, `/robots.txt` | Dynamic Route | Tenant-scoped | Dynamic tenant PWA manifest, product/page sitemap, robots rules |

---

## 5. Observability & Platform System Health Routes

| Route | Scope / Auth | Description |
|---|---|---|
| `/platform/system-health` | Platform Owner (`platform.dashboard:view`) | Read-only live Prometheus health dashboard (uptime, req/s, 5xx, p95, Celery, Postgres, Redis, SLO error budget, top tenants by errors) + Grafana deep link |
| `/api/rum` | Public (`POST`) | Validated Core Web Vitals (`LCP`, `INP`, `CLS`, `FCP`, `TTFB`) beacon recorded into OTel histograms |
| `/monitoring` | Public (Sentry tunnel) | Next.js Sentry tunnel route bypassed by multi-tenant middleware to prevent ad-blocker drops |
