#!/bin/sh
set -e

apply_direct_database_url() {
    if [ -n "${DIRECT_DATABASE_URL:-}" ]; then
        echo "Using DIRECT_DATABASE_URL for bootstrap/migrations."
        export DATABASE_URL="${DIRECT_DATABASE_URL}"
        export USE_PGBOUNCER=0
        export DB_CONN_MAX_AGE=0
    fi
}

if [ "${SKIP_DB_BOOTSTRAP:-0}" = "1" ]; then
    if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
        apply_direct_database_url
        echo "Running shared schema migrations..."
        python manage.py migrate_schemas --shared --noinput
        echo "Running tenant schema migrations..."
        python manage.py migrate_schemas --noinput
        echo "Repairing public shared asset schema if needed..."
        python manage.py repair_public_asset_schema
        echo "Syncing feature registry..."
        python manage.py sync_features
        echo "Seeding public billing packages..."
        python manage.py seed_pos_catalog
        echo "Seeding platform roles..."
        python manage.py seed_platform_roles || true
        echo "Ensuring superadmin account exists..."
        python manage.py create_superadmin || true
    else
        echo "Skipping DB bootstrap/migrations (SKIP_DB_BOOTSTRAP=1)."
    fi
    exec "$@"
fi

apply_direct_database_url

echo "Ensuring pg_trgm extension exists (trigram search indexes)..."
# Use psycopg directly. django-tenants' DB backend imports ContentType at
# module load, so `from django.db import connection` before django.setup()
# raises AppRegistryNotReady and crash-loops the container.
python - <<'PY'
import os

import psycopg

url = os.environ.get("DATABASE_URL", "")
if not url:
    raise SystemExit("DATABASE_URL is required to install pg_trgm.")
if url.startswith("postgres://"):
    url = "postgresql://" + url[len("postgres://") :]
with psycopg.connect(url, autocommit=True) as conn:
    conn.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
print("pg_trgm ready.")
PY

echo "Collecting static files..."
python manage.py collectstatic --noinput

echo "Running shared schema migrations..."
python manage.py migrate_schemas --shared --noinput

echo "Running tenant schema migrations..."
python manage.py migrate_schemas --noinput

echo "Repairing public shared asset schema if needed..."
python manage.py repair_public_asset_schema

echo "Syncing feature registry..."
python manage.py sync_features

echo "Seeding public billing packages..."
python manage.py seed_pos_catalog

echo "Seeding platform roles..."
python manage.py seed_platform_roles || true

echo "Ensuring superadmin account exists..."
python manage.py create_superadmin || true

echo "Starting server..."
exec "$@"
