COMPOSE   ?= docker compose
SECRETS   := POSTGRES_PASSWORD JWT_SECRET ELASTIC_PASSWORD KIBANA_SYSTEM_PASSWORD LOGSTASH_WRITER_PASSWORD GRAFANA_ADMIN_PASSWORD
SERVICES  ?= api game jobs judge proxy
BACKUPS   := backups

TOPIC      ?= prefix sums
DIFFICULTY ?= 1400
COUNT      ?= 1

# $(call require,VAR,example): stop with a usage message when VAR is empty.
require = $(if $(strip $($(1))),,$(error $(1) is required, e.g. make $@ $(1)=$(2)))

.DEFAULT_GOAL := all
.PHONY: all help env check-host up down stop restart re clean fclean ps logs \
        install typecheck test build \
        gen pending review approve reject export-bank backup restore

all: up

help:
	@echo "Usage: make [target] [VAR=value]"
	@echo
	@grep -hE '^[a-z][a-zA-Z0-9_-]*:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-13s %s\n", $$1, $$2}'

env: ## Create .env from .env.example and generate any missing password
	@test -f .env || { cp .env.example .env && echo "created .env from .env.example"; }
	@for v in $(SECRETS); do \
	  if ! grep -Eq "^$$v=[^[:space:]]" .env; then \
	    val=$$(openssl rand -hex 24 2>/dev/null || od -An -N24 -tx1 /dev/urandom | tr -d ' \n'); \
	    if grep -q "^$$v=" .env; then \
	      awk -v k="$$v" -v val="$$val" 'index($$0, k "=") == 1 { $$0 = k "=" val } { print }' .env > .env.tmp && mv .env.tmp .env; \
	    else \
	      [ -z "$$(tail -c1 .env)" ] || echo >> .env; \
	      printf '%s=%s\n' "$$v" "$$val" >> .env; \
	    fi; \
	    echo "  generated $$v"; \
	  fi; \
	done
	@chmod 600 .env

check-host: ## Warn if this Linux host blocks the judge's sandbox
	@f=/proc/sys/kernel/apparmor_restrict_unprivileged_userns; \
	if [ -r $$f ] && [ "$$(cat $$f)" = 1 ]; then \
	  echo "warning: this host blocks unprivileged user namespaces, so the judge will refuse to start."; \
	  echo "         Fix: sudo sysctl kernel.apparmor_restrict_unprivileged_userns=0 (see README, Prerequisites)"; \
	fi

up: env check-host
	$(COMPOSE) up --build -d
	@echo
	@echo "Cryptoleet: $$(grep -E '^PUBLIC_ORIGIN=' .env | cut -d= -f2- | tr -d '\r' || true) (self-signed certificate: accept the warning)"
	@echo "Grafana:    https://localhost:3001   Kibana: https://localhost:5601 (1-2 minutes after the first start)"

down:
	$(COMPOSE) down

stop:
	$(COMPOSE) stop

restart:
	$(COMPOSE) restart

re: down up

clean:
	$(COMPOSE) --profile tools down --remove-orphans

fclean:
	@echo "Deleting every volume: the database, the problem bank, logs, metrics and certificates."
	$(COMPOSE) --profile tools down --volumes --remove-orphans --rmi local

ps:
	$(COMPOSE) ps -a

logs:
	$(COMPOSE) logs -f $(SERVICES)

install: ## Install what the tests need (Node 22, Python 3.13 and uv)
	npm ci
	cd judge && uv sync
	cd backend && uv sync

typecheck:
	npm run typecheck

test: ## Run every test: frontend, judge, generator
	npm test
	cd judge && uv run pytest -q
	cd backend && sh generator/tests/run.sh -q

build:
	npm run build

# Problem generator

gen: ## Generate problems: make gen TOPIC="greedy" DIFFICULTY=1600 COUNT=2
	$(COMPOSE) run --rm generator generate --topic "$(TOPIC)" --difficulty $(DIFFICULTY) --count $(COUNT)

pending: ## List the problems waiting for review
	$(COMPOSE) run --rm generator list --status pending_review

review: ## Show a problem for review: make review ID=<id> (PROGRAMS=1 adds the code)
	$(call require,ID,<problem id>)
	$(COMPOSE) run --rm generator review $(ID) $(if $(PROGRAMS),--programs)

approve: ## Approve a problem for races: make approve ID=<id> BY=<login>
	$(call require,ID,<problem id>)
	$(call require,BY,<your login>)
	$(COMPOSE) run --rm generator approve $(ID) --by "$(BY)"

reject: ## Reject a problem: make reject ID=<id> BY=<login> NOTE="why"
	$(call require,ID,<problem id>)
	$(call require,BY,<your login>)
	$(call require,NOTE,"two valid answers when n = 1")
	$(COMPOSE) run --rm generator reject $(ID) --by "$(BY)" --note "$(NOTE)"

export-bank: ## Save the approved problems to ./bank-export/bank.json
	$(COMPOSE) run --rm generator export-bank /export/bank.json

# Database backups

backup:
	@mkdir -p $(BACKUPS)
	@f=$(BACKUPS)/cryptoleet-$$(date +%Y%m%d-%H%M%S).dump; \
	$(COMPOSE) exec -T db sh -c 'pg_dump -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" --format=custom' > $$f \
	  && echo "saved $$f" || { rm -f $$f; echo "backup failed (is the site running?)"; exit 1; }

restore: ## Restore a dump: make restore FILE=backups/cryptoleet-<date>.dump
	$(call require,FILE,backups/cryptoleet-20261215-120000.dump)
	@test -f "$(FILE)" || { echo "no such file: $(FILE)"; exit 1; }
	$(COMPOSE) stop api game
	$(COMPOSE) exec -T db sh -c 'pg_restore -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" --clean --if-exists --no-owner' < "$(FILE)"
	$(COMPOSE) start api game
