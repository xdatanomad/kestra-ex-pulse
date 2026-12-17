# Pulse demo. Everything runs locally in Docker.
KESTRA = docker compose -p pulse-kestra -f kestra/docker-compose.yml --env-file kestra/.env
DEMO   = docker compose -p pulse

.PHONY: help net up kestra demo bootstrap down reset check mcp-config status logs clean

help:
	@echo "make up         start Kestra 2.0 + demo services, deploy flows and namespace files (first run takes a few minutes)"
	@echo "make reset      restore the demo to its starting state (10 days of history, AI on)"
	@echo "make check      run the preflight flow (DB, app, Docker runner)"
	@echo "make mcp-config write the Claude Desktop / Claude Code MCP config (gitignored)"
	@echo "make down       stop everything (data kept)"
	@echo "make clean      stop everything and DELETE all data"

net:
	@docker network inspect pulse-net >/dev/null 2>&1 || docker network create pulse-net

kestra: net
	$(KESTRA) up -d

demo: net
	$(DEMO) up -d --build

up: kestra demo bootstrap

bootstrap:
	@scripts/bootstrap.sh

reset:
	@curl -fsS -X POST localhost:8000/api/reset >/dev/null && curl -fsS -X POST "localhost:8000/api/toggle/ai?on=true" >/dev/null && echo "demo reset"

check:
	@python3 scripts/kapi.py run pulse infra_check

mcp-config:
	@python3 scripts/make_mcp_config.py

status:
	@docker ps --filter network=pulse-net --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

logs:
	@docker logs -f pulse-app

down:
	-$(DEMO) down
	-$(KESTRA) down

clean:
	-$(DEMO) down -v
	-$(KESTRA) down -v
