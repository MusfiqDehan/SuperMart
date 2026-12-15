-- Create read-only monitoring role for postgres-exporter & pgbouncer-exporter.
-- Run once on the production Postgres instance:
--   docker compose -f docker-compose.prod.yml exec -T db \
--     psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v pw="'<STRONG_PASSWORD>'" \
--     -f - < backend/deploy/create_monitoring_role.sql

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'supermart_monitor') THEN
    CREATE ROLE supermart_monitor LOGIN PASSWORD :'pw';
  ELSE
    ALTER ROLE supermart_monitor WITH LOGIN PASSWORD :'pw';
  END IF;
END
$$;

GRANT pg_monitor TO supermart_monitor;
GRANT CONNECT ON DATABASE supermart TO supermart_monitor;
