# syntax=docker/dockerfile:1.7
# Production multi-stage Dockerfile — Pure Bun (build + standalone runtime)
FROM oven/bun:1-alpine AS deps
WORKDIR /app
COPY package.json bun.lock* ./
RUN bun install --frozen-lockfile || bun install

FROM oven/bun:1-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

ARG NEXT_PUBLIC_APEX_DOMAINS=supermart.musfiqdehan.com
ARG NEXT_PUBLIC_ROOT_DOMAIN=supermart.musfiqdehan.com
ARG NEXT_PUBLIC_APP_NAME=SuperMart
ARG NEXT_PUBLIC_SENTRY_DSN=
ARG NEXT_PUBLIC_SENTRY_ENVIRONMENT=production
ARG SENTRY_RELEASE=dev
ARG SENTRY_ORG=
ARG SENTRY_PROJECT=supermart-frontend

ENV NEXT_PUBLIC_APEX_DOMAINS=${NEXT_PUBLIC_APEX_DOMAINS}
ENV NEXT_PUBLIC_ROOT_DOMAIN=${NEXT_PUBLIC_ROOT_DOMAIN}
ENV NEXT_PUBLIC_APP_NAME=${NEXT_PUBLIC_APP_NAME}
ENV NEXT_PUBLIC_SENTRY_DSN=${NEXT_PUBLIC_SENTRY_DSN}
ENV NEXT_PUBLIC_SENTRY_ENVIRONMENT=${NEXT_PUBLIC_SENTRY_ENVIRONMENT}
ENV NEXT_PUBLIC_SENTRY_RELEASE=${SENTRY_RELEASE}
ENV SENTRY_RELEASE=${SENTRY_RELEASE}
ENV SENTRY_ORG=${SENTRY_ORG}
ENV SENTRY_PROJECT=${SENTRY_PROJECT}
ENV NEXT_TELEMETRY_DISABLED=1

# Upload source maps during build when BuildKit secret `sentry_auth_token` is supplied;
# skips cleanly when absent (offline/local builds) and deletes .map files afterward.
RUN --mount=type=secret,id=sentry_auth_token,required=false \
    sh -c 'if [ -f /run/secrets/sentry_auth_token ]; then export SENTRY_AUTH_TOKEN="$(cat /run/secrets/sentry_auth_token)"; fi; bun run build'

# Production standalone runner uses Node 22 (officially supported by Next.js NFT
# and @sentry/nextjs; Bun remains the package manager and build tool above).
FROM node:22-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3002
ENV HOSTNAME=0.0.0.0

RUN addgroup -S nextjs && adduser -S nextjs -G nextjs

COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nextjs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nextjs /app/.next/static ./.next/static

USER nextjs
EXPOSE 3002

CMD ["node", "server.js"]
