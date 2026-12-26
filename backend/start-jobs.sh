#!/bin/sh
# The `jobs` process: a Celery worker that also keeps the schedule. One is enough.
exec celery -A config.celery worker --beat --schedule "${TMPDIR:-/tmp}/celerybeat-schedule" --pool solo --loglevel INFO
