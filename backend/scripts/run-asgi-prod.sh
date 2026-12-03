#!/bin/sh
set -e

PORT="${PORT:-8002}"
BIND="${ASGI_BIND:-0.0.0.0}"
WORKERS="${ASGI_WORKERS:-4}"

# gunicorn + uvicorn workers, not daphne: daphne runs a single process with no
# worker option, so every sync Django view was serialized through one
# thread_sensitive executor thread and a slow query blocked unrelated requests.
# Nothing here uses channels/websockets, so nothing needs daphne.
exec gunicorn config.asgi:application \
  -k config.workers.DjangoUvicornWorker \
  -w "${WORKERS}" \
  -b "${BIND}:${PORT}" \
  --max-requests 1000 \
  --max-requests-jitter 100 \
  --access-logfile - \
  --error-logfile -
