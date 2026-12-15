# SuperMart Multi-Tenant E-Commerce SaaS — System Architecture

## 1. Overview

SuperMart is a schema-per-tenant multi-tenant e-commerce and retail SaaS platform composed of:
- **Backend (`backend/`)**: Django 6.1, `django-tenants` (PostgreSQL 18 public + per-tenant schemas), Django REST Framework, SimpleJWT, Django Channels (Redis 8 channel layer), Celery Worker + Beat, ReportLab, and `pywebpush`, served via Gunicorn + `DjangoUvicornWorker` ASGI on internal port `8002`.
- **Web Frontend (`frontend/`)**: Next.js App Router, React 19, TypeScript (`strict: true`), **Bun** (`oven/bun:1-alpine`) package manager and runtime, Tailwind CSS v4, shadcn/ui, TanStack Query, Zustand, Framer Motion (`motion`), Recharts, TanStack Table, React Hook Form + Zod, Sonner, and PWA Service Worker on internal port `3002`.
- **Desktop POS (`desktop-app/`)**: Existing Tauri 2 + React offline desktop POS client (backward compatibility strictly preserved).
- **Edge Reverse Proxy (`traefik/`)**: Standalone shared VPS Traefik v3.7 instance owning the external `traefik_proxy` network, terminating TLS (Let's Encrypt DNS-01 for `supermart.musfiqdehan.com` + `*.supermart.musfiqdehan.com`, and Let's Encrypt HTTP-01 via `customdomains` for verified tenant custom domains).

---

## 2. Deployment & Container Topology

Two central root Docker Compose files are the single source of truth for SuperMart:
- **Local Development (`/docker-compose.local.yml`, project `supermart-local`)**:
  - `frontend` (`oven/bun:1-alpine`, hot-reloading `bun run dev --port 3002`, published `3002:3002`)
  - `backend` (`python:3.14.4-slim`, Gunicorn + `DjangoUvicornWorker`, auto-seeds features/roles/catalog/demo tenant, published `8002:8002`)
  - `celery_worker` & `celery_beat`
  - `redis` (`redis:8.8-alpine`, published `6381:6379`)
  - `db` (`postgres:18.4-alpine`, published `5452:5432`)
- **Production VPS (`/docker-compose.prod.yml`, project `supermart`)** + Blue-Green overlay (`/docker-compose.deploy.yml`):
  - Attaches `frontend` and `backend` to internal `supermart_app_network` and external `traefik_proxy`.
  - Runs `pgbouncer` (`POOL_MODE=session` — required for `django-tenants` `SET search_path`), `db`, `redis`, `redis-sysctl-init`, `celery_worker`, and `celery_beat` strictly on `supermart_app_network` with zero public DB/Redis host ports.
  - Preserves existing named Docker volumes (`supermart_postgres_data`, `supermart_backend_static`, `supermart_backend_media`).
  - Mounts shared volume `supermart_traefik_generated` read-write in `backend` (`/etc/supermart/traefik-generated`) and read-only in `traefik` (`/etc/traefik/dynamic/supermart-generated`).

---

## 3. Domain & Multi-Tenant Host Resolution

| Environment | Platform Apex (Marketing + `/platform/*`) | Tenant Subdomains (Storefront `/` + Tenant Admin `/dashboard/*`) | Custom Domains |
|---|---|---|---|
| **Production VPS** | `supermart.musfiqdehan.com` | `*.supermart.musfiqdehan.com` (e.g. `tenant1.supermart.musfiqdehan.com`, `kamal.supermart.musfiqdehan.com`) | Verified tenant domains synced to `supermart_traefik_generated/custom-domains.yml` |
| **Local Dev** | `localhost:3002`, `127.0.0.1:3002` | `*.localhost:3002` (e.g. `demo.localhost:3002`, `tenant1.localhost:3002`) | Simulated via `/etc/hosts` + `Domain` row |

### Request Routing Path

1. **Production Edge (Traefik v3.7)**:
   - Priority `110`: `(Host(supermart.musfiqdehan.com) || HostRegexp(*.supermart.musfiqdehan.com)) && (PathPrefix(/api) || PathPrefix(/admin/) || Path(/admin) || PathPrefix(/media) || PathPrefix(/static))` → `supermart-backend:8002`.
   - Priority `110`: `... && PathPrefix(/ws)` → `supermart-backend:8002` (with `ws-headers@file`).
   - Priority `95`: All other HTTPS paths on platform apex & subdomains → `supermart-frontend:3002`.
   - Priority `80` (HTTP `:80`): Redirects browser traffic to HTTPS (excluding plain-HTTP ADMS device endpoints).
   - Verified Custom Domains (`supermart_traefik_generated/custom-domains.yml`): explicit `Host(...)` routers for frontend (`priority: 85`), API/media/static (`priority: 105`), and WS (`priority: 105`) using `certResolver: customdomains`.
2. **Local Development (No Traefik)**:
   - Next.js Route Handlers at `/api/v1/[...path]` and `/media/[...path]` proxy browser requests to `INTERNAL_API_URL=http://backend:8002`, forwarding the incoming `Host` header, cookies, and `X-Requested-With: XMLHttpRequest` so browser traffic stays strictly same-origin.
3. **Next.js Host Classifier (`frontend/src/proxy.ts`)**:
   - Classifies the normalized incoming `Host` header against `NEXT_PUBLIC_APEX_DOMAINS`.
   - **Apex**: routes to `(marketing)/*` and `(platform)/platform/*`.
   - **Tenant Host**:
     - `/dashboard/*`, `/pos/*`, `/login`, `/invite/*`, `/setup-password` → internal rewrite to `/_tenant/admin/*`.
     - `/`, `/products/*`, `/cart`, `/checkout`, `/account/*`, `/store/order`, `/pages/*`, `/scan/*` → internal rewrite to `/_tenant/storefront/*`.
   - **Tenant Isolation Invariant**: The frontend **never** selects PostgreSQL schemas or accepts user-supplied schema query/header overrides from browsers. `django-tenants` resolves the tenant exclusively from `Host` (or signed JWT `tenant_schema` for authenticated API calls).
4. **Tenant Lifecycle States**:
   - Next.js Server Components probe `GET /api/v1/tenancy/public/resolve/` on tenant hosts:
     - `404` → `UnknownStorefrontView`
     - `suspended` / `cancelled` / `!is_enabled` → `SuspendedStorefrontView`
     - `storefront_enabled: false` → `StorefrontUnavailableView` on public storefront routes (while keeping `/dashboard/*` and `/login` accessible for tenant staff).

---

## 4. Three-Actor Authentication & Session Architecture

SuperMart separates three completely disjoint identity domains, all using **`httpOnly` cookies** (zero tokens in `localStorage` or browser JS storage):

| Actor | DB Table | Cookies | CSRF Guard | Refresh & Logout |
|---|---|---|---|---|
| **Platform Owner** | `public.tenancy_user` | `supermart_platform_access` (2h), `supermart_platform_refresh` (7d) | `X-Requested-With: XMLHttpRequest` | `POST /api/v1/platform-owner/auth/refresh/` & `.../logout/` |
| **Tenant Staff** | `<schema>.tenancy_user` | `supermart_access` (2h), `supermart_refresh` (7d) | `X-Requested-With: XMLHttpRequest` | `POST /api/v1/tenancy/auth/refresh/` & `.../logout/` |
| **Storefront Customer** | `<schema>.ecommerce_customeraccount` | `supermart_store_session` (14d) + guest `supermart_store_cart` (30d) | `X-Requested-With: XMLHttpRequest` | Cookie session + `POST /api/v1/ecommerce/storefront/auth/logout/` |

### Cross-Subdomain Login Handoff (`/_auth/handoff`)
When a tenant user signs in at apex `https://supermart.musfiqdehan.com/login` with `{email, password, subdomain}`:
1. Django authenticates the user and mints a single-use opaque `handoff_code` stored in Redis (30s TTL, bound to `tenant_schema` and `user_id`).
2. Apex redirects the browser to `https://{subdomain}.supermart.musfiqdehan.com/_auth/handoff?code={handoff_code}` (path `/_auth/*` is outside `/api/*` so Traefik always delivers it to Next.js).
3. The Next.js Route Handler exchanges `code` server-to-server via `POST http://backend:8002/api/v1/tenancy/auth/handoff/exchange/`, forwards the returned `Set-Cookie` (`supermart_access`, `supermart_refresh`) on the tenant host origin, and redirects `302` to `/dashboard`.

---

## 5. API Integration & State Architecture

- **Server Components (RSC)**: Use `src/lib/api/server.ts`, calling `INTERNAL_API_URL` (`http://backend:8002`) with forwarded `Host` and `Cookie` headers for fast initial SSR, tenant metadata, and SEO/OG/JSON-LD rendering.
- **Client Components**: Use `src/lib/api/client.ts` (same-origin `/api/v1/*`, automatic `X-Requested-With: XMLHttpRequest`, single-flight coalesced `401` refresh retry, Zod schema parsing with `omit_empty` defaults) wrapped in **TanStack Query** (`src/lib/api/query-keys.ts`).
- **Zustand (`src/stores/`)**: Strictly client-only ephemeral/UI state (`ui.store.ts` sidebar/dialogs, `storefront-cart.store.ts` optimistic/offline IndexedDB cart queue, `editor.store.ts` visual storefront draft state, `pos-cart.store.ts` active POS basket). Server data is never duplicated into Zustand.
- **`omit_empty` Normalization**: Django's response builder strips `None`, `{}`, and `[]` (except `"items"`). All frontend Zod schemas explicitly default optional arrays/objects/nullables so UI code is 100% type-safe.

---

## 6. Storefront Engine & Theme Registry

- **Data Model**: `StorefrontSettings` persists `active_theme` (`supermarket | minimal | boutique | marketplace`), `draft_config` JSON, `published_config` JSON, `favicon`, and commerce/payment/shipping settings, paired with `StorefrontPage` and `StorefrontNavigation`.
- **Theme Registry (`frontend/src/themes/`)**:
  - `registry.ts` defines a strict `StorefrontTheme` contract (`Header`, `Hero`, `CategorySection`, `ProductCard`, `ProductGrid`, `PromoSection`, `ProductDetailLayout`, `Footer`).
  - Shared business primitives (`src/themes/shared/`) encapsulate cart mutations, filtering, price/tax formatting, variant selection, and checkout summaries without hardcoding presentation or tenant content.
  - Visual Editor (`/dashboard/storefront`) renders an isolated `<iframe>` pointing at `/?preview=draft` sized to Desktop (`1440px`), Tablet (`768px`), or Mobile (`390px`), syncing unsaved edits instantaneously over `window.postMessage` (origin-verified).

---

## 7. Real-Time, Notifications & PWA Security Boundaries

- **Django Channels (`/ws/tenant/`, `/ws/platform/`)**: Authenticated via `httpOnly` JWT cookie on handshake, joining strictly scoped Redis groups (`tenant:{schema}:staff`, `tenant:{schema}:user:{id}`, `platform:staff`). Reconnects with jittered exponential backoff and triggers targeted TanStack Query invalidation + Sonner toasts.
- **PWA (`app/manifest.ts` + `public/sw.js`)**:
  - Dynamic manifest adapts name, theme color, and icons to the resolved tenant on tenant hosts (or SuperMart on apex).
  - Service Worker caches static app shell assets (`/_next/static/*`, icons, fonts) and public storefront GET endpoints (`/api/v1/ecommerce/storefront/config|home|catalog|product|categories/`) using Stale-While-Revalidate keyed by origin.
  - **Strict Private Isolation**: Authenticated API responses (`/api/v1/platform-owner/*`, `/api/v1/tenancy/me/*`, `/api/v1/inventory/*`, `/api/v1/hrm/*`, `/api/v1/billing/*`, `/api/v1/ecommerce/admin/*`, `/api/v1/ecommerce/storefront/account|orders|me/*`) are **Network-Only** and never written to Cache Storage. Logout posts `{type: "CLEAR_USER_CACHES"}` to the active Service Worker to purge any runtime caches.
  - **Offline Cart**: Guest/customer cart edits persist locally in IndexedDB; on `online` recovery, the client calls `PUT /api/v1/ecommerce/storefront/cart/sync/` to reconcile prices and stock changes before checkout. Checkout is strictly online-only with client-generated UUID `idempotency_key`.

---

## 8. Observability, Tracing & Monitoring

- **Distributed Tracing**: Traefik v3 (opt-in on SuperMart routers) → Next.js (`@opentelemetry/sdk-trace-base` + `AsyncLocalStorageContextManager`, proxy & SSR W3C `traceparent` + `X-Request-ID` propagation) → Django ASGI (`opentelemetry-instrumentation-asgi` + Django/Psycopg/Redis/Celery/urllib + Channels mixin) → shared OTel Collector (tail sampling + PII scrubbing) → Tempo (7-day retention + service-graph/span-metrics generator).
- **Metrics & SLOs**: OTel metrics pushed to Prometheus (`supermart_tenant_*`, business KPIs, Web Vitals via `/api/rum`) plus `postgres`, `pgbouncer`, `redis`, `celery`, and `blackbox` exporters.
- **Structured Logs**: `structlog` (Django/Celery) and `pino` (Next.js) emit JSON with `trace_id`/`span_id`/`request_id`/`tenant`; Grafana Alloy ships Docker stdout logs to Loki with click-through TraceID correlation.
- **Error Tracking**: Sentry Cloud (EU) for backend/browser errors with BuildKit source-map upload, `/monitoring` tunnel route, and Moderate PII scrubbing.
- **Platform Health Surface**: `/platform/system-health` queries `GET /api/v1/platform-owner/system-health/` (fixed PromQL allowlist, 30s Redis cache).
- See [docs/observability.md](observability.md) for conventions, local `make obs-up` workflow, and alert runbooks.
