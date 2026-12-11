# SuperMart

**Multi-tenant retail, POS, inventory, and e-commerce SaaS platform** built with **Next.js 15 (App Router, Bun)** and **Django 6 (`django-tenants`, DRF, Celery, PostgreSQL, Redis)** behind **Traefik v3**.

Every tenant operates inside an isolated PostgreSQL schema with its own subdomain (`tenant.supermart.musfiqdehan.com`) or verified custom domain, customizable 4-theme storefront, multi-branch/multi-warehouse inventory, Web POS, and installable PWA.

---

## Key Capabilities

- **Platform Website (`/`)**: Scroll-driven 2.5D parallax supermarket showcase with Day/Night ("Lights On / After Hours") modes, live subdomain availability checker (**Claim Your Store**), and direct **View Demo Store** access.
- **Platform Administration (`/platform/*`)**: Global dashboard analytics, tenant lifecycle management (provision, activate, suspend, **Read-Only mode**), subscription plans, coupons, centralized **4-layer Feature Management** (global → plan → per-tenant override → role RBAC), platform roles & permissions, audit logs, and global branding.
- **Tenant Workspace (`/dashboard/*`, `/pos`)**: Store overview KPIs & sales charts, catalog (products, variants, categories, brands, attributes, barcode/QR labels), multi-branch & multi-warehouse inventory, procurement, Web POS, online/POS orders, customers, promotions & coupons, HRM, notifications, custom domains, and visual storefront builder.
- **Multi-Theme Customer Storefront (`*.supermart.musfiqdehan.com`)**: 4 distinct storefront layouts (**Modern Supermarket**, **Minimal Commerce**, **Premium Boutique**, **Grocery Marketplace**), product discovery, cart with offline sync, checkout (COD & SSLCommerz), order tracking, and customer accounts (orders, saved addresses, wishlist, verified reviews).
- **Dynamic Branding, SEO & PWA**: Live primary-color inheritance from Platform Settings to tenants, dynamic `/api/favicon` (custom upload → logo → live-tinted mark), dynamic 1200×630 OpenGraph/Twitter social covers (`/api/og`) compositing Nano Banana backdrop plates with live branding & product photos, and a host-aware `/manifest.webmanifest` + service worker.

---

## Repository Structure

```text
.
├── frontend/                   # Next.js 15 App Router + TypeScript + Tailwind v4 + Bun
│   ├── public/layers/          # 2.5D parallax scene plates (WebP)
│   ├── public/og/              # 1200×630 Nano Banana social cover backdrops (JPEG)
│   ├── src/app/                # Marketing, /platform, /tenant/admin, /tenant/storefront, /api/*
│   ├── src/components/         # Shared UI, dashboards, storefront, branding & parallax
│   ├── src/themes/             # 4-theme storefront registry + shared commerce primitives
│   └── tests/                  # Vitest unit/component tests & Playwright E2E specs
├── backend/                    # Django 6 + django-tenants + DRF + Celery + Channels
│   ├── apps/                   # tenancy, platform_owner, access, billing, branch, inventory, ecommerce, hrm, notifications
│   ├── config/                 # Settings (base, local, test, prod), ASGI/WSGI, Celery
│   └── shared/                 # Base models, response envelopes, media assets, cursor pagination
├── traefik/                    # Edge reverse proxy, TLS, wildcard & custom-domain routing
├── docs/                       # Architecture, API map, route map, feature matrix, design system
├── Makefile                    # Unified local dev, seed, test, build & production commands
├── docker-compose.local.yml    # Full local stack (Frontend, Backend, Celery, Postgres, Redis)
└── docker-compose.prod.yml     # Production VPS stack (Traefik-integrated)
```

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router, Turbopack), React 19, TypeScript (strict), Tailwind CSS v4, shadcn/ui, Lucide React, Motion, TanStack Query & Table, Zustand, React Hook Form + Zod, Recharts, Sonner, Sharp, Bun |
| **Backend** | Django 6, `django-tenants` (schema-per-tenant PostgreSQL), Django REST Framework, Channels (WebSockets), Celery + Celery Beat, Redis, Pillow, `drf-spectacular` (OpenAPI) |
| **Testing** | Pytest (`pytest-django`), Vitest + Testing Library, Playwright |
| **Infrastructure** | Docker Compose, Traefik v3 (wildcard HTTPS + dynamic custom-domain sync) |

---

## Quick Start (Local Development)

### 1. Prerequisites
- **Docker** & **Docker Compose**
- **GNU Make**
- **Bun** (for running host-side frontend typecheck, lint, unit tests, and production builds)

### 2. Environment Setup
If `backend/.env.local` and `backend/.env.local.celery` do not exist yet:

```bash
cp backend/.env.example backend/.env.local
cp backend/.env.local.celery.example backend/.env.local.celery
```

Ensure these local overrides are set in `backend/.env.local`:
- `DATABASE_URL=postgresql://supermart_user:supermart_password@db:5432/supermart_db` (from host tools, Postgres is exposed on `localhost:5452`)
- `USE_PGBOUNCER=0`
- `ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,.localhost`

### 3. Boot & Seed the Local Stack

```bash
make up        # Starts frontend (:3002), backend (:8002), celery, postgres (:5452), redis (:6381)
make seed      # Syncs features, platform roles, superadmin, POS catalog, demo tenant & 20 photographed products
make health    # Verifies frontend (/healthz) and backend (/api/v1/health/ready/)
```

### 4. Local URLs & Demo Credentials

| Surface | URL | Credentials |
| :--- | :--- | :--- |
| **Platform Landing** | http://localhost:3002 | Public |
| **Platform Admin** | http://localhost:3002/platform/login | `admin@example.com` / `change-me` |
| **Demo Customer Storefront** | http://demo.localhost:3002 | Public (coupons: `WELCOME10`, `PANTRY5`, `FRESH15`) |
| **Demo Tenant Admin & POS** | http://demo.localhost:3002/login | `demo@localhost` / `DemoPass123!` |
| **Demo Customer Account** | http://demo.localhost:3002/account/login | `shopper@localhost` / `DemoPass123!` |
| **Backend OpenAPI Docs** | http://localhost:8002/api/v1/docs/ | — |

---

## Common Commands

Run `make help` to see all targets. Most frequently used:

| Command | Description |
| :--- | :--- |
| `make up` / `make down` | Start or stop the local Docker stack |
| `make restart SERVICE=backend` | Restart a single service (`frontend`, `backend`, `celery_worker`, etc.) |
| `make migrate` | Apply shared + tenant schema migrations |
| `make seed` | Idempotently sync features, roles, superadmin, demo tenant & rich demo catalog/orders |
| `make check` | Run frontend `typecheck`, `eslint`, and `vitest` unit/component tests |
| `make build` | Run Next.js production build |
| `make test-be ARGS="apps/..."` | Run backend pytest suite (passes `DJANGO_SETTINGS_MODULE=config.settings.test`) |
| `make test-e2e` | Run Playwright end-to-end tests |
| `make check-all` | Run all frontend checks + full backend pytest suite |

---

## Production Deployment (VPS + Traefik)

Production uses `traefik/docker-compose.traefik.yml` and `docker-compose.prod.yml`:
- **Apex / Platform Admin**: `https://supermart.musfiqdehan.com`
- **Tenant Subdomains**: `https://<tenant>.supermart.musfiqdehan.com`
- **Verified Custom Domains**: Synced dynamically to Traefik file provider via `make prod-sync-domains`.

```bash
make traefik-up          # Start shared Traefik edge proxy
make prod-build          # Build and start production services
make prod-migrate        # Run shared + tenant schema migrations
make prod-sync-domains   # Sync verified custom tenant domains to Traefik
```

---

## Documentation

- [docs/architecture.md](docs/architecture.md) — Multi-tenant system architecture, SSR & proxy flow
- [docs/api-integration-map.md](docs/api-integration-map.md) — Backend endpoint inventory & response contracts
- [docs/route-map.md](docs/route-map.md) — Platform, Tenant Admin, and Storefront route hierarchy
- [docs/feature-matrix.md](docs/feature-matrix.md) — 4-layer feature gating & role permission matrix
- [docs/design-system.md](docs/design-system.md) — Design tokens, palette inheritance, and component primitives
- [backend/README.md](backend/README.md) — Backend-specific setup & Django architecture
- [traefik/README.md](traefik/README.md) — Traefik TLS & routing configuration
- [AGENTS.md](AGENTS.md) — Concise engineering invariants & context pointers for AI coding agents
