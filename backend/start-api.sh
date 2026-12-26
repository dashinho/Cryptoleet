#!/bin/sh
# The `api` process. One worker on purpose: rate limits and metrics live in its memory.
exec gunicorn config.wsgi --bind "${HOST:-0.0.0.0}:${PORT:-3000}" --workers 1 --threads "${API_THREADS:-10}" --graceful-timeout 10 --no-control-socket
