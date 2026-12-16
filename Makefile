.DEFAULT_GOAL := help
SHELL := /bin/bash

COMPOSE_LOCAL      := docker compose -f docker-compose.local.yml
COMPOSE_PROD       := docker compose -f docker-compose.prod.yml
COMPOSE_TRAEFIK    := docker compose -f traefik/docker-compose.traefik.yml
COMPOSE_MONITORING := docker compose --env-file traefik/.env -f traefik/docker-compose.monitoring.yml
BUN                := $(shell command -v bun 2>/dev/null || echo /home/musfiq/.bun/bin/bun)

SERVICE ?=
ARGS    ?=

.PHONY: help \
	up up-build down down-v restart ps logs logs-fe logs-be stats health \
	obs-up obs-down monitoring-up \
	traefik-up traefik-down prod-up prod-build prod-down prod-ps prod-logs prod-migrate prod-sync-domains \
	be-shell django-shell migrate makemigrations seed sync-features test-be \
	fe-shell fe-install typecheck lint build test-fe test-e2e check check-all

##@ General
help: ## Show this help message
	@awk 'BEGIN {FS = ":.*##"; printf "\n\033[1mSuperMart Makefile\033[0m\n"} \
		/^[a-zA-Z0-9_-]+:.*?##/ { printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2 } \
		/^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) }' $(MAKEFILE_LIST)
	@echo ""

##@ Local Docker Stack (http://localhost:3002 & http://localhost:8002)
up: ## Start local stack in background
	$(COMPOSE_LOCAL) up -d

up-build: ## Build and start local stack in background
	$(COMPOSE_LOCAL) up --build

up-d-build: ## Build and start local stack in background
	$(COMPOSE_LOCAL) up -d --build

down: ## Stop local stack (keeps volumes)
	$(COMPOSE_LOCAL) down

down-v: ## Stop local stack and remove volumes (destructive!)
	$(COMPOSE_LOCAL) down -v

restart: ## Restart local stack or a single SERVICE=<name>
	$(COMPOSE_LOCAL) restart $(SERVICE)

ps: ## List local container status
	$(COMPOSE_LOCAL) ps

logs: ## Tail local logs (optional SERVICE=<name>)
	$(COMPOSE_LOCAL) logs -f --tail=100 $(SERVICE)

logs-fe: ## Tail local frontend logs
	$(COMPOSE_LOCAL) logs -f --tail=100 frontend

logs-be: ## Tail local backend logs
	$(COMPOSE_LOCAL) logs -f --tail=100 backend

stats: ## Show CPU/RAM/IO stats for local containers
	docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.BlockIO}}" \
		supermart-frontend-local supermart-backend-local supermart-db-local supermart-redis-local $$(docker ps -q -f name=^supermart-otel-lgtm-local$$ | xargs -r docker inspect --format '{{.Name}}' | sed 's/^\///')

##@ Observability (Opt-in local Grafana LGTM at http://localhost:3300)
obs-up: ## Start local stack with OTel + Grafana LGTM (Grafana at http://localhost:3300)
	OTEL_SDK_DISABLED=false $(COMPOSE_LOCAL) --profile observability up -d

obs-down: ## Stop local Grafana LGTM and disable local OTel SDKs
	$(COMPOSE_LOCAL) --profile observability stop otel-lgtm
	OTEL_SDK_DISABLED=true $(COMPOSE_LOCAL) up -d

monitoring-up: ## (VPS) Start or refresh the shared monitoring stack (Collector, Tempo, Alloy, Prometheus, Grafana)
	$(COMPOSE_MONITORING) up -d

health: ## Check local frontend & backend health endpoints
	@curl -fsS http://localhost:3002/healthz && echo ""
	@curl -fsS http://localhost:8002/api/v1/health/ready/ && echo ""

##@ Production VPS Stack + Traefik (supermart.musfiqdehan.com)
traefik-up: ## Start shared Traefik edge proxy
	$(COMPOSE_TRAEFIK) up -d

traefik-down: ## Stop shared Traefik edge proxy
	$(COMPOSE_TRAEFIK) down

prod-up: ## Start production stack in background
	$(COMPOSE_PROD) up -d

prod-build: ## Build and start production stack
	$(COMPOSE_PROD) up -d --build

prod-down: ## Stop production stack
	$(COMPOSE_PROD) down

prod-ps: ## List production container status
	$(COMPOSE_PROD) ps

prod-logs: ## Tail production logs (optional SERVICE=<name>)
	$(COMPOSE_PROD) logs -f --tail=100 $(SERVICE)

prod-migrate: ## Run shared + tenant schema migrations in production
	$(COMPOSE_PROD) exec backend python manage.py migrate_schemas --shared
	$(COMPOSE_PROD) exec backend python manage.py migrate_schemas

prod-sync-domains: ## Sync verified tenant custom domains to Traefik
	$(COMPOSE_PROD) exec backend python manage.py sync_traefik_custom_domains

##@ Backend (Django / Pytest)
be-shell: ## Open shell inside local backend container
	$(COMPOSE_LOCAL) exec backend sh

django-shell: ## Open Django shell inside local backend container
	$(COMPOSE_LOCAL) exec backend python manage.py shell

migrate: ## Run shared + tenant schema migrations locally
	$(COMPOSE_LOCAL) exec backend python manage.py migrate_schemas --shared
	$(COMPOSE_LOCAL) exec backend python manage.py migrate_schemas

makemigrations: ## Create Django migrations (ARGS="<app>")
	$(COMPOSE_LOCAL) exec backend python manage.py makemigrations $(ARGS)

sync-features: ## Sync canonical feature registry to DB
	$(COMPOSE_LOCAL) exec backend python manage.py sync_features

seed: ## Sync features, roles, superadmin, POS catalog, and demo tenant + fixtures
	$(COMPOSE_LOCAL) exec backend python manage.py sync_features
	$(COMPOSE_LOCAL) exec backend python manage.py seed_platform_roles
	$(COMPOSE_LOCAL) exec backend python manage.py create_superadmin
	$(COMPOSE_LOCAL) exec backend python manage.py seed_pos_catalog
	$(COMPOSE_LOCAL) exec backend python manage.py seed_demo_tenant
	$(COMPOSE_LOCAL) exec backend python manage.py seed_demo_storefront

test-be: ## Run backend pytest suite (ARGS="apps/..." to filter)
	$(COMPOSE_LOCAL) exec -T -e DJANGO_SETTINGS_MODULE=config.settings.test backend pytest $(ARGS)

##@ Frontend (Bun / Next.js)
fe-shell: ## Open shell inside local frontend container
	$(COMPOSE_LOCAL) exec frontend sh

fe-install: ## Install frontend dependencies with Bun
	cd frontend && $(BUN) install

typecheck: ## Run TypeScript typecheck (tsc --noEmit)
	cd frontend && $(BUN) run typecheck

lint: ## Run ESLint on frontend
	cd frontend && $(BUN) run lint

build: ## Run Next.js production build
	cd frontend && $(BUN) run build

test-fe: ## Run frontend Vitest unit/component tests
	cd frontend && $(BUN) run test $(ARGS)

test-e2e: ## Run frontend Playwright E2E tests
	cd frontend && $(BUN) run test:e2e $(ARGS)

check: typecheck lint test-fe ## Run all frontend checks (typecheck + lint + Vitest)

check-all: check test-be ## Run frontend checks + full backend pytest suite
