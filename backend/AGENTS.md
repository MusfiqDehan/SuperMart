# AGENTS.md — SuperMart Backend

Django 6 multi-tenant POS/ERP API (django-tenants + DRF + Celery + Redis + PostgreSQL, Daphne ASGI on `:8002`). See `README.md` for full docs; only non-obvious, durable notes live here.

## Cursor Cloud specific instructions

The cloud VM is provisioned by the environment update script (host tooling + JS deps) and a base snapshot that already has **Docker** installed and configured (fuse-overlayfs storage, containerd-snapshotter disabled). The backend runs entirely in Docker Compose; it is **not** run on the host.

### Running the backend stack

The central Docker Compose files live at the **repository root** (`../docker-compose.local.yml`, `../docker-compose.prod.yml`, `../docker-compose.deploy.yml`) and orchestrate Postgres, Redis, Django backend, Celery worker/beat, and the Bun Next.js frontend together.

- From the repository root, start everything:
  `docker compose -f docker-compose.local.yml up -d`
  (add `--build` after changing `Dockerfile`/`requirements.txt`).
- If the Docker daemon is not running yet in a fresh session, start it once:
  `sudo nohup dockerd > /tmp/dockerd.log 2>&1 &` (then `sudo chmod 666 /var/run/docker.sock`).
- Ports: backend `http://localhost:8002`, Postgres host `:5452`, Redis host `:6381`. Health: `GET /api/v1/health/ready/`. OpenAPI docs: `/api/v1/docs/`.
- First boot (and every backend container recreate) auto-runs migrations + seeds features/roles/catalog + creates the superadmin via `entrypoint.sh`. Recreating the `backend` container re-runs this bootstrap, so it can take ~30s to become healthy.

### Env files (gitignored — must exist before `up`)

`.env.local` and `.env.local.celery` are gitignored and created during environment setup. Non-obvious local values that differ from `.env.example`:
- `DATABASE_URL=postgresql://supermart_user:supermart_password@db:5432/supermart_db` and `USE_PGBOUNCER=0` — the local compose file has **no PgBouncer**, so point at the `db` service directly (the example defaults to `pgbouncer:6432`).
- `ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,.localhost` — the leading-dot `.localhost` is required so tenant subdomains (e.g. `demo.localhost`) are accepted; otherwise tenant-scoped requests raise `DisallowedHost`.
- `SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD` are the platform superadmin login.
If these files are missing (e.g. fresh clone), recreate them: `cp .env.example .env.local && cp .env.local.celery.example .env.local.celery`, then apply the three overrides above.

### Running tests (important gotcha)

`pytest.ini` sets `DJANGO_SETTINGS_MODULE=config.settings.test`, but the backend container's environment exports `config.settings.local`, which **overrides** the ini and leaks the debug toolbar into tests — causing ~330 setup errors (`NoReverseMatch: 'djdt' is not a registered namespace`). Always pass the test settings explicitly:

```
docker compose -f docker-compose.local.yml exec -e DJANGO_SETTINGS_MODULE=config.settings.test backend pytest
```

With that, the suite passes. The first run is slow (builds tenant test schemas); add `--reuse-db` on repeat runs to speed things up.

### Dependency changes

Backend Python deps live inside the Docker image. Code is bind-mounted (`.:/app`) so code edits hot-reload, but `requirements.txt` changes are **not** picked up until you rebuild: `docker compose -f docker-compose.local.yml build backend && docker compose -f docker-compose.local.yml up -d backend`. The update script does not rebuild the image.

### Provisioning a tenant + POS user (no direct management command)

Tenants are created via the self-service flow, not a management command:
1. `POST /api/v1/tenancy/register/` with `{subdomain, company_name, admin_email, admin_full_name, plan}`.
2. A verification email is enqueued and delivered by the **Celery beat** `process_email_queue` task to the console email backend — read the token from the `celery_worker` logs (`docker compose ... logs celery_worker`). The URL is quoted-printable encoded (`=3D` → `=`, trailing `=` = soft line break).
3. `POST /api/v1/tenancy/password/setup/` with `{token, password, confirm_password}` — this creates the tenant schema, the owner user, and grants the `admin` role (which has `pos` ≥ `edit`).
4. Tenant login: `POST /api/v1/tenancy/auth/login/` with `{email, password, subdomain}`. Tenant-scoped requests resolve the tenant by `Host` (e.g. `-H "Host: <sub>.localhost"`) or the `X-Tenant-Subdomain` header.
