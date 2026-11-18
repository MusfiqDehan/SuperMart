# SuperMart — Backend

Multi-tenant Point of Sale API for SuperMart, a PoS ERP platform. Built with **Django 6**, **django-tenants**, **Django REST Framework**, **Celery**, **Redis**, and **PostgreSQL 18**. The ASGI server is **Daphne** on port **8002**.

## Table of contents

- [Overview](#overview)
- [Tech stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Run locally](#run-locally)
- [Local services](#local-services)
- [Local dev tooling](#local-dev-tooling)
- [Environment configuration](#environment-configuration)
- [Common operations](#common-operations)
- [Project layout](#project-layout)
- [Production deployment](#production-deployment)
- [Health checks](#health-checks)
- [Related docs](#related-docs)
- [Troubleshooting](#troubleshooting)

## Overview

| Item | Detail |
|------|--------|
| API | http://localhost:8002 |
| OpenAPI (local) | http://localhost:8002/api/v1/docs/ |
| API prefix | `/api/v1/` |
| Tenancy | Schema-based via django-tenants (public + per-tenant schemas) |

Pair with the [frontend](../frontend/README.md) on port **3002** for full local development.

## Tech stack

| Component | Local | Production |
|-----------|-------|------------|
| App server | Daphne on `:8002` | Daphne via `scripts/run-asgi-prod.sh` |
| Framework | Django 6 + DRF + SimpleJWT | Same |
| Tenancy | django-tenants | Same |
| Database | PostgreSQL 18 | PostgreSQL 18 + PgBouncer |
| Cache / broker | Redis 8 | Redis 8 |
| Task queue | Celery worker + beat | Celery worker + beat |
| API docs | drf-spectacular | Disabled / restricted as configured |
| Reverse proxy | — | Traefik (external network) |
| Tests | pytest + pytest-django | CI |

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose v2
- For production: Traefik on the external `traefik_proxy` network

## Run locally

```bash
cd backend

# 1. Create environment files
cp .env.example .env.local
cp .env.local.celery.example .env.local.celery

# 2. Edit .env.local — set POSTGRES_* and SUPERADMIN_* at minimum.
#    For Docker Compose, DATABASE_URL should use the db service:
#    DATABASE_URL=postgresql://<user>:<password>@db:5432/<dbname>

# 3. Build and start
docker compose -f docker-compose.local.yml up --build -d

# 4. Follow first-boot logs (migrations + superadmin seed)
docker compose -f docker-compose.local.yml logs -f backend
```

**API:** http://localhost:8002  
**OpenAPI docs:** http://localhost:8002/api/v1/docs/ (local settings only)

On first start the backend entrypoint:

1. Collects static files
2. Runs shared + tenant schema migrations
3. Syncs the feature registry
4. Seeds platform roles
5. Creates the superadmin account (`SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD`)

Celery services set `SKIP_DB_BOOTSTRAP=1` so they do not re-run migrations.

Local Compose also provisions an Advance demo tenant when `SEED_DEMO_TENANT=true` (see `.env.example`). Open `http://demo.localhost:3002` and sign in with `DEMO_TENANT_EMAIL` / `DEMO_TENANT_PASSWORD` (defaults `demo@localhost` / `DemoPass123!`). The production entrypoint never runs this seeder.

## Local services

| Service | Host port | Internal port |
|---------|-----------|---------------|
| Backend | 8002 | 8002 |
| PostgreSQL | 5452 | 5432 |
| Redis | 6381 | 6379 |
| Celery worker | — | — |
| Celery beat | — | — |

## Local dev tooling

When `DEBUG=true` and `DJANGO_SETTINGS_MODULE=config.settings.local`:

| Tool | URL |
|------|-----|
| OpenAPI (Swagger) | `/api/v1/docs/` |
| Debug toolbar | `/__debug__/` |
| Silk profiler | `/silk/` |

First-time Silk setup on the host (outside Docker), if needed:

```bash
DJANGO_SETTINGS_MODULE=config.settings.local python manage.py migrate_schemas --shared
```

## Environment configuration

```bash
cp .env.example .env.local
cp .env.local.celery.example .env.local.celery
cp .env.example .env.prod
cp .env.pgbouncer.prod.example .env.pgbouncer.prod
```

Docker Compose loads configuration from env files only (no inline `environment:` blocks in compose for app secrets).

| File | Used by |
|------|---------|
| `.env.local` | `backend`, `db`, shared vars for Celery |
| `.env.local.celery` | `celery_worker`, `celery_beat` (sets `SKIP_DB_BOOTSTRAP=1`) |
| `.env.prod` | `backend`, `celery_worker`, `celery_beat`, `db` |
| `.env.pgbouncer.prod` | `pgbouncer` (`DATABASE_URL` → `db:5432`, pool settings) |

Templates (committed): `.env.example`, `.env.local.celery.example`, `.env.pgbouncer.prod.example`

### Key variables

| Variable | Local (Docker) | Production |
|----------|----------------|------------|
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` | `config.settings.production` |
| `SKIP_DB_BOOTSTRAP` | `1` in `.env.local.celery` only | `1` in `.env.prod` |
| `DATABASE_URL` | `postgresql://…@db:5432/…` | `postgresql://…@pgbouncer:6432/…` |
| `DIRECT_DATABASE_URL` | — | `postgresql://…@db:5432/…` (migrations) |
| `REDIS_PASSWORD` | From `.env.local` | Strong secret in `.env.prod` (must match Redis URLs) |
| `REDIS_*` / `CELERY_*` | `redis://:PASSWORD@redis:6379/…` | Same pattern in `.env.prod` |
| `PUBLIC_DOMAIN` | `localhost` | Your public domain |
| `PORT` | `8002` | `8002` |
| `ASGI_WORKERS` | — | e.g. `2` in `.env.prod` |
| `FRONTEND_BASE_URL` | `http://localhost:3002` | Your frontend origin |

**Host access** (outside the compose network):

- PostgreSQL: `localhost:5452`
- Redis: `localhost:6381` (password required)
- Backend: `localhost:8002`

### PostgreSQL credentials (Docker)

The `db` service reads standard Postgres image variables from your env file:

```env
POSTGRES_DB=your_db
POSTGRES_USER=your_user
POSTGRES_PASSWORD=change-me
```

PostgreSQL 18 stores data under `/var/lib/postgresql` (versioned subdirectory). Do not mount `/var/lib/postgresql/data` with PG 18.

## Common operations

### Logs

```bash
# Local
docker compose -f docker-compose.local.yml logs -f backend celery_worker

# Production
docker compose -f docker-compose.prod.yml logs -f backend celery_worker
```

### Migrations

```bash
# Local — also automatic on backend start
docker compose -f docker-compose.local.yml exec backend \
  python manage.py migrate_schemas --shared --noinput
docker compose -f docker-compose.local.yml exec backend \
  python manage.py migrate_schemas --noinput

# Production — use DIRECT_DATABASE_URL (bypass PgBouncer)
docker compose -f docker-compose.prod.yml run --rm \
  -e RUN_MIGRATIONS=1 backend \
  python manage.py migrate_schemas --shared --noinput
```

### Django shell

```bash
docker compose -f docker-compose.local.yml exec backend python manage.py shell
```

### Tests

```bash
docker compose -f docker-compose.local.yml exec backend pytest
```

### Stop

```bash
docker compose -f docker-compose.local.yml down
# Add -v to remove named volumes (destroys database data)
```

## Project layout

```
backend/
├── apps/                    # Django apps (tenancy, access, billing, branch, …)
├── config/                  # Settings, URLs, ASGI/WSGI, OpenAPI hooks
├── shared/                  # Cross-cutting utilities, pagination, middleware
├── scripts/                 # Deploy and ASGI helpers
├── docs/                    # API summary, CI/CD notes
├── deploy/                  # Production PostgreSQL config
├── docker-compose.local.yml
├── docker-compose.prod.yml
├── docker-compose.deploy.yml
├── Dockerfile
├── entrypoint.sh            # Migrations, seeding, superadmin bootstrap
├── manage.py
├── requirements.txt
├── .env.example
├── .env.local.celery.example
└── .env.pgbouncer.prod.example
```

## Production deployment

Production uses `docker-compose.prod.yml` with Traefik for TLS, PgBouncer for pooling, and resource limits per service.

### Prerequisites

1. DNS for your apex domain and `*.yourdomain.com`
2. Traefik on network `traefik_proxy` with an ACME resolver (e.g. `letsencrypt`)
3. `.env.prod` and `.env.pgbouncer.prod` configured
4. `deploy/postgresql.conf` present on the host
5. Firewall: restrict host Postgres/Redis ports to trusted IPs if exposed

### Configure `.env.prod`

At minimum:

```env
SECRET_KEY=<strong-random-key>
DEBUG=false
ALLOWED_HOSTS=*
PORT=8002

POSTGRES_DB=your_db
POSTGRES_USER=your_user
POSTGRES_PASSWORD=<secret>

DATABASE_URL=postgresql://your_user:<password>@pgbouncer:6432/your_db
DIRECT_DATABASE_URL=postgresql://your_user:<password>@db:5432/your_db
USE_PGBOUNCER=1

PUBLIC_DOMAIN=yourdomain.com
TENANT_BASE_DOMAIN=yourdomain.com
BACKEND_BASE_URL=https://yourdomain.com
FRONTEND_BASE_URL=https://yourdomain.com
CSRF_TRUSTED_ORIGINS=https://yourdomain.com,https://*.yourdomain.com
CORS_ALLOW_ALL_ORIGINS=false
CORS_ALLOWED_ORIGIN_REGEXES=^https://([a-z0-9-]+\.)?yourdomain\.com$
```

URL-encode special characters in database passwords (e.g. `@` → `%40`).

### Deploy

```bash
cd backend

docker compose -f docker-compose.prod.yml build

# First deploy — run migrations
docker compose -f docker-compose.prod.yml run --rm \
  -e RUN_MIGRATIONS=1 \
  -e DIRECT_DATABASE_URL="${DIRECT_DATABASE_URL}" \
  backend /bin/sh -c "python manage.py migrate_schemas --shared --noinput && python manage.py migrate_schemas --noinput"

# Optional first-deploy setup
docker compose -f docker-compose.prod.yml run --rm backend python manage.py sync_features
docker compose -f docker-compose.prod.yml run --rm backend python manage.py seed_platform_roles
docker compose -f docker-compose.prod.yml run --rm backend python manage.py create_superadmin
docker compose -f docker-compose.prod.yml run --rm backend python manage.py collectstatic --noinput

docker compose -f docker-compose.prod.yml up -d
```

### Production services

| Service | Role |
|---------|------|
| `backend` | ASGI app (port 8002, Traefik-routed) |
| `celery_worker` | Background tasks |
| `celery_beat` | Scheduled tasks |
| `pgbouncer` | Session pool to PostgreSQL |
| `db` | PostgreSQL 18 |
| `redis` | Cache + Celery broker |

Traefik typically routes HTTPS for the apex domain and tenant subdomains to the backend for:

- `/api`, `/admin`, `/media`, `/static`
- `/ws` (WebSocket)
- `/iclock`, `/cdata`, `/getrequest`, `/devicecmd` (ADMS devices)

### Production host ports

| Port | Service | Notes |
|------|---------|-------|
| 8002 | Backend | Internal (`expose`); Traefik publishes HTTPS |
| 5452 | PostgreSQL | Ops / backup — firewall recommended |
| 6380 | Redis | Ops / debug — firewall recommended |

## Health checks

| Endpoint | Scope |
|----------|-------|
| `GET /api/v1/health/ready/` | Readiness (DB + cache) |
| `GET /api/v1/health/tenant/` | Tenant routing probe |

Production Docker healthcheck pattern:

```bash
curl -fsS -H "Host: yourdomain.com" -H "X-Forwarded-Proto: https" \
  http://127.0.0.1:8002/api/v1/health/ready/
```

## Related docs

| Doc | Purpose |
|-----|---------|
| [`docs/API_SUMMARY.md`](docs/API_SUMMARY.md) | API surface summary |
| [`docs/production-cicd.md`](docs/production-cicd.md) | Production CI/CD |
| [Frontend README](../frontend/README.md) | UI setup |

## Troubleshooting

**Cannot connect to PostgreSQL from the host**  
Use port `5452`, not `5432`.

**Cannot connect to Redis from the host**  
Local mapped port is `6381` (prod often `6380`). Include the password:  
`redis-cli -a "$REDIS_PASSWORD" -p 6381 ping`

**Redis authentication warnings**  
Ensure `REDIS_PASSWORD` matches the password in `REDIS_*` / `CELERY_*` URLs, then recreate Redis:  
`docker compose -f docker-compose.local.yml up -d --force-recreate redis`

**Redis `Memory overcommit must be enabled`**  
Compose runs a one-shot `redis-sysctl-init` service. If the warning persists on the host:

```bash
sudo sysctl vm.overcommit_memory=1
# persist: sudo ./scripts/redis-host-sysctl.sh
```

**Celery tasks not running**  
Check `celery_worker` logs and confirm `CELERY_BROKER_URL` resolves to `redis://:PASSWORD@redis:6379/0` inside the compose network.

**Production 502 / healthcheck failing**  
Confirm Daphne listens on `8002`, `PUBLIC_DOMAIN` matches Traefik host rules, and Traefik targets port `8002`.

**PostgreSQL upgrade (17 → 18)**  
Back up first. PG 18 expects the volume at `/var/lib/postgresql`. Migrate with `pg_dump` / restore or `pg_upgrade`.

**Traefik not routing**  
Create the network if missing: `docker network create traefik_proxy`, and ensure the backend container is attached to it.
