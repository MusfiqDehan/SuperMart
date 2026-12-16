# SuperMart Observability, Tracing & Monitoring

## 1. Architecture & Signal Flow

SuperMart uses a hybrid observability stack combining self-hosted OpenTelemetry + Grafana LGTM (Tempo, Prometheus, Loki, Grafana Alloy) on the shared VPS with Sentry Cloud (EU) for error grouping and release tracking.

```mermaid
flowchart LR
  Browser["Browser (@sentry/nextjs + WebVitalsReporter)"] -->|traceparent| Traefik["Traefik v3 (OTLP spans, JSON logs)"]
  Traefik --> Next["Next.js (Bun build / Node 22 runner, OTel SDK HTTP, pino, /api/rum)"]
  Next -->|traceparent + X-Request-ID| Django["Django ASGI (OTel SDK, structlog, Sentry)"]
  Django --> PgBouncer --> Postgres
  Django --> Redis
  Django -->|task headers| Celery["Celery Worker & Beat"]
  Traefik & Next & Django & Celery -->|OTLP| Collector["OTel Collector (tail sampling + scrub)"]
  Collector --> Tempo["Tempo (7d traces + span metrics)"]
  Collector -->|OTLP HTTP| Prometheus["Prometheus (15d metrics + exemplars)"]
  Tempo -->|remote_write| Prometheus
  Alloy["Grafana Alloy (Docker log discovery)"] --> Loki["Loki (14d JSON logs)"]
  Exporters["postgres / pgbouncer / redis / celery / blackbox exporters"] --> Prometheus
  Grafana["Grafana (dashboards + Telegram/Email alerting)"] --> Prometheus & Tempo & Loki
  Browser & Next & Django & Celery -. errors .-> Sentry["Sentry Cloud (EU)"]
```

## 2. Correlation Model

| Signal pair | Join key | How it works |
|-------------|----------|--------------|
| Trace ↔ Log | `trace_id`, `span_id` | Every structlog/pino JSON log embeds active OTel IDs. Loki has a `TraceID` derived field linking straight to Tempo; Tempo `tracesToLogsV2` jumps back to Loki. |
| Trace ↔ Metric | Exemplars (`trace_id`) | Prometheus runs with `--enable-feature=exemplar-storage` and links exemplars to Tempo. |
| Trace ↔ Sentry | `trace_id` tag + `otel.trace_url` | `scrub_sentry_event` attaches active `trace_id` and a Grafana Tempo deep-link. |
| Request ↔ Support | `X-Request-ID` | Validated/generated in Next.js proxy and `RequestContextMiddleware`, echoed in response headers, propagated into Celery headers. |
| Tenant | `tenant.schema`, `tenant.id` | Present on every span, log line, and Sentry event. |

## 3. Metric Naming & Label-Cardinality Invariants

1. **Tenant label restriction**: `tenant` is allowed **only** on `supermart_tenant_requests_total{tenant,status_class}` and `supermart_tenant_request_duration_seconds{tenant}`. Never attach `tenant`, `user_id`, `order_id`, email, phone, or raw URL paths as labels on any other Prometheus metric.
2. **Bounded enums only**: Business and RUM metrics use strictly bounded enums:
   - `supermart_pos_checkouts_total{outcome}` & `supermart_pos_checkout_duration_seconds{outcome}`
   - `supermart_storefront_orders_total{outcome}`
   - `supermart_payment_attempts_total{gateway,outcome}`
   - `supermart_tenant_signups_total{outcome}`
   - `supermart_login_failures_total{portal}`
   - `supermart_stock_alerts_total`
   - `supermart_ws_connections{consumer}`
   - `supermart_celery_beat_tick_total`
   - `supermart_web_vitals_seconds{metric,surface,rating}` & `supermart_web_vitals_cls{surface,rating}`
   - `supermart_proxy_upstream_duration_seconds{status_class}`
3. **Adding a new business metric**: Register the OTel instrument lazily in `backend/shared/observability/metrics.py` (with label allowlists) and call the wrapper helper from the domain service.

## 4. PII & Scrubbing Policy (Moderate)

- **Traces, Metrics, Logs**: Strict scrubbing. Request/response bodies are never recorded; SQL query parameters are disabled (`PsycopgInstrumentor` without parameter capture); `scrub.py` / `scrub.ts` redact `password`, `token`, `secret`, `authorization`, `cookie`, `otp`, `pin`, `card`, `cvv`, `bkash`, `trx`, `address`, `phone`, `email`; the OTel Collector's `attributes/scrub` processor provides defense-in-depth.
- **Sentry Cloud**: Strips request bodies, cookies, and sensitive headers via `before_send` / `beforeSend`, while preserving `user` (`id`, `email`, `phone`) for customer support lookups.

## 5. Local Development Workflow

Local telemetry is **disabled by default** (`OTEL_SDK_DISABLED=true`, zero network calls, zero extra RAM):

```bash
# Start opt-in all-in-one Grafana LGTM (Grafana at http://localhost:3300, admin/admin)
make obs-up

# Stop LGTM and return to zero-overhead local mode
make obs-down
```

## 6. Production Rollout & Alert Runbook

### VPS Setup Checklist
1. Create Sentry EU projects (`supermart-backend`, `supermart-frontend`), copy DSNs into `backend/.env.prod` and `frontend/.env.prod`, and export `SENTRY_AUTH_TOKEN` during `make prod-build` for BuildKit source-map upload.
2. Copy `traefik/.env.example` → `traefik/.env` and set `GRAFANA_ADMIN_PASSWORD`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and optional SMTP vars.
3. Run `backend/deploy/create_monitoring_role.sql` on Postgres and add `POSTGRES_MONITOR_USER` / `POSTGRES_MONITOR_PASSWORD` to `backend/.env.prod` and `backend/.env.pgbouncer.prod`.
4. Refresh Traefik and the monitoring stack:
   ```bash
   make traefik-up
   make monitoring-up
   IMAGE_TAG=$(git rev-parse --short HEAD) make prod-build
   ```

### Alert Runbook Summary

| Alert | First Check |
|-------|-------------|
| `SuperMart API 5xx Rate High` / `SLO Fast Burn` | Open **Service Overview (RED)** → click trace exemplar → inspect failing Django/psycopg span and Sentry issue. |
| `SuperMart API p95 Latency High` / `POS Checkout p95 Slow` | Filter Tempo by `duration > 1s` + `http.route` to spot N+1 queries or lock contention. |
| `Payment Gateway Failure Spike` | Check Tempo spans on `*/payments/*` and `*/callback/*` + Loki `{compose_service="backend"} |= "SSLCommerz" or |= "bKash"`. |
| `Celery Queue Backlog High` / `No Active Workers` | Inspect `supermart-celery` dashboard and `docker logs supermart-celery-worker`. |
| `Celery Beat Heartbeat Missing` | Restart `supermart-celery-beat` and verify `/tmp/celerybeat.pid` lock is clean. |
| `Postgres Connections High` / `PgBouncer Waiting` | Check `supermart-datastores` dashboard; inspect `pg_stat_activity` for idle-in-transaction sessions. |
| `Redis Memory High` | Check `supermart-datastores` eviction rate; review cache TTLs or raise `--maxmemory`. |
| `Blackbox Probe Down` | Check Traefik logs (`{container_name="traefik"}`) and `make health` on the VPS. |
