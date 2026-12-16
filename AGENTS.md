# AGENTS.md — SuperMart Monorepo

Repo-level invariants, gotchas, and context pointers for working across the **Next.js 15 (`frontend/`)** and **Django 6 (`backend/`)** multi-tenant SaaS monorepo. Check `Makefile` and `package.json` for standard commands rather than relying on stale summaries.

## Runtime & Tooling Invariants

- **Package manager**: Use **Bun** (`/home/musfiq/.bun/bin/bun`) or `make` targets for all frontend installs, scripts, and builds.
- **Docker execution**: Run Django management commands, migrations, and pytest inside the `supermart-backend-local` container via `make` or `docker compose -f docker-compose.local.yml`.
- **Pytest settings override**: Always run backend tests with `make test-be` (or `-e DJANGO_SETTINGS_MODULE=config.settings.test`). The container exports `config.settings.local`, which loads `django-debug-toolbar` and breaks test URL resolution unless overridden. Pass `--reuse-db` in `ARGS` for fast repeat runs.
- **Isolated `.next` cache**: Local Docker mounts `frontend_next_cache_local:/app/.next` so container Turbopack artifacts stay separate from host `make build` runs. Avoid creating root-owned files inside host `frontend/.next`.
- **Container scope**: Operate only on `supermart-*` services defined in `docker-compose.*.yml` and `traefik/docker-compose.traefik.yml`.

## Multi-Tenant & Auth Architecture

- **Backend is the source of truth**: Tenant schema isolation (`django-tenants`), RBAC, feature entitlements, and read-only enforcement live authoritatively in Django. Frontend checks control UX only; never invent endpoints, fields, or duplicate backend business logic.
- **Host routing**: `frontend/src/lib/tenant/host.ts` classifies requests into `apex` (`localhost`, `supermart.musfiqdehan.com`) vs `tenant` (`*.localhost`, `*.supermart.musfiqdehan.com`, verified custom domains). `frontend/src/middleware.ts` rewrites tenant hosts to `/tenant/admin/*` (for `/dashboard`, `/pos`, `/login`, `/invite`, password routes) and `/tenant/storefront/*` (everything else), bypassing `/api`, `/media`, `/manifest.webmanifest`, and static asset prefixes.
- **Streaming proxies & HttpOnly auth**: Browser requests call relative `/api/v1/*` and `/media/*` (rewritten to `/api/media/*` in `frontend/next.config.ts`). Next.js proxies stream requests to `INTERNAL_API_URL` (`http://backend:8002`) while forwarding `Host` and cookies. Store auth tokens in HttpOnly cookies, never `localStorage`.
- **Tenant Read-Only mode**: `TenantReadOnlyMiddleware` (immediately after `MobileAwareTenantMainMiddleware` in `backend/config/settings/base.py`) rejects all non-safe (`POST`/`PUT`/`PATCH`/`DELETE`) requests on tenants with `Tenant.is_read_only=True` using HTTP `403` and `error_code: "TENANT_READ_ONLY"`, while keeping `GET`/`HEAD`/`OPTIONS`, `/api/v1/tenancy/auth/`, `/api/v1/ecommerce/storefront/auth/`, and `/api/v1/platform-owner/` accessible. `AccessMeView` overlays live `is_read_only` after cache lookup so toggles propagate immediately.

## Feature Governance, Branding & SEO

- **4-layer feature gating**: Access requires all 4 layers to pass: global feature flag (`FeatureRegistry`) → subscription package entitlement → per-tenant override → user role permission level (`none < view < edit < full`), plus `!is_read_only` for any level above `view`. Features are defined canonically in `backend/apps/tenancy/feature_registry.py` and synced via `make sync-features` (platform admins toggle availability rather than creating dynamic keys).
- **Live palette inheritance**: `PlatformSettings.primary_color` / `secondary_color` propagate to all tenants where `Tenant.uses_platform_branding=True`. Custom store name, logo/favicon/social-cover, and colors are gated by `custom_store_name`, `custom_logo`, and `custom_theme_color`. Changing `Tenant.features` directly in tests requires calling `invalidate_tenant_features(tenant.id)` from `shared.cache.helpers`.
- **Dynamic favicon, OG covers & PWA manifest**:
  - `/api/favicon` resolves `custom favicon → tenant company_logo → live-tinted SuperMartMark` (SVG or `sharp`-rendered PNG).
  - `/api/og` composites 1200×630 PNGs via `next/og` `ImageResponse` over Satori-safe JPEGs in `frontend/public/og/*.jpg` (and converts `.webp` product/logo uploads to PNG via `sharp` because Satori does not decode WebP).
  - `/manifest.webmanifest` (`frontend/src/app/manifest.webmanifest/route.ts`) dynamically emits host-scoped name, `theme_color`, and icon URLs.

## Backend API Gotchas

- **Null stripping**: `shared.responses.success_response` strips `None` values from dict payloads; read nullable keys with `.get(...)` in Python tests and optional chaining in TypeScript.
- **Cursor pagination**: Backend views use `paginator.get_pagination_metadata()` (not `get_pagination_meta()`). Frontend tables consume `useCursorPagination()` with `DataTable`.
- **Product serializer fields**: `/api/v1/inventory/products/` returns `price`, `cost`, `min_qty_alert`, and `images` as string URL arrays (`["/media/..."]`). Storefront product detail lives at `GET /api/v1/ecommerce/storefront/product/?slug=<slug>` (singular `product`, query param `slug` or `id`).
- **Assets without migrations**: Singleton branding assets (`platform_favicon`, `platform_social_cover`, `storefront_favicon`, `storefront_social_cover`) attach via `AssetAttachmentService` using `role="thumbnail"` or `role="cover"`.
- **Observability & metric cardinality**: Backend observability lives in `backend/shared/observability/` (structlog JSON, OpenTelemetry traces/metrics, Sentry scrubbing) and frontend observability in `frontend/src/lib/observability/` + `src/instrumentation.ts`. Never add `tenant`, `user_id`, or raw URL paths as Prometheus labels outside the dedicated `supermart_tenant_*` RED metrics.

## Completion Gate

Before closing a task, verify every relevant check is green:
1. Backend changes: run targeted pytest via `make test-be ARGS="<path> -q --reuse-db"` and apply/verify migrations with `make migrate` if models changed.
2. Frontend changes: run `make check` (`tsc --noEmit`, `eslint .`, `vitest run`) and `make build` whenever routes, layouts, or `next.config.ts` change.
3. Live demo sanity: when testing against the local `demo` tenant (`demo.localhost:3002`), leave `demo` active and writable (`is_read_only=False`).

## Context Pointers

- **Backend Docker env overrides, Celery bootstrap, and tenant registration flow** → read `backend/AGENTS.md` when provisioning tenants, debugging `DisallowedHost`/PgBouncer, or rebuilding the Python image.
- **Full REST endpoint contracts & payload schemas** → read `docs/api-integration-map.md` when integrating or modifying an API module.
- **App Router segments, middleware rewrites, and auth portals** → read `docs/route-map.md` when adding or moving pages.
- **Canonical feature keys, package gating, and permission matrix** → read `docs/feature-matrix.md` when wiring feature or RBAC gates.
- **System architecture, caching, and WebSocket events** → read `docs/architecture.md` when modifying SSR, proxies, or real-time channels.
- **Telemetry, logging fields, metric naming, PII rules & alert runbook** → read `docs/observability.md` when adding spans, metrics, logs, or dashboards.
- **Color tokens, typography, and component rules** → read `docs/design-system.md` when building new UI surfaces.
