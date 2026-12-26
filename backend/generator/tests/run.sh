#!/bin/sh
# Runs the generator's tests on a temporary PostgreSQL container: sh generator/tests/run.sh
set -e
db=$(docker run -d --rm -e POSTGRES_PASSWORD=test -p 127.0.0.1::5432 --tmpfs /var/lib/postgresql/data postgres:17-alpine)
trap 'docker stop "$db" >/dev/null' EXIT
until docker exec "$db" pg_isready -h 127.0.0.1 -q; do sleep 0.5; done
export DATABASE_URL="postgres://postgres:test@$(docker port "$db" 5432)/postgres"
uv run pytest "$@"
