FROM python:3.14.4-slim

# Prevent .pyc files and enable unbuffered logging
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
# Tell uv to install into the system Python (no extra venv needed inside the image)
ENV UV_SYSTEM_PYTHON=1

ARG APP_UID=1000
ARG APP_GID=1000

WORKDIR /app

# Install system deps, uv (pinned, from PyPI — no curl|shell scripts), and Python deps
COPY requirements.txt .
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpq-dev gcc curl build-essential \
 && pip install --no-cache-dir "uv==0.14.0" \
 && uv pip install --system --no-cache -r requirements.txt \
 && groupadd --gid ${APP_GID} app \
 && useradd --uid ${APP_UID} --gid ${APP_GID} --create-home --shell /usr/sbin/nologin app \
 && apt-get purge -y build-essential \
 && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/*

# Copy project source
COPY . .

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh \
 && mkdir -p /app/staticfiles /app/media /app/.cache \
 && chown -R app:app /app /entrypoint.sh

EXPOSE 8002

USER app

ENTRYPOINT ["/entrypoint.sh"]
CMD ["gunicorn", "config.asgi:application", "-k", "config.workers.DjangoUvicornWorker", "-w", "2", "-b", "0.0.0.0:8002", "--access-logfile", "-"]
