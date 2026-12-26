#!/bin/sh
# One-shot setup of Kibana (the "kibana-setup" service in docker-compose.yml): imports the
# data view, saved searches, charts and the "Cryptoleet logs" dashboard from
# infra/elk/kibana/saved-objects.ndjson. overwrite=true makes it safe to run on every start.
set -eu

KIBANA=http://kibana:5601
AUTH="elastic:${ELASTIC_PASSWORD}"

echo "waiting for Kibana..."
until curl -s -u "$AUTH" "$KIBANA/api/status" | grep -q '"level":"available"'; do sleep 3; done

echo "importing saved objects"
# kbn-xsrf: Kibana's protection against cross-site requests; API clients must send it.
result=$(curl -sS --fail-with-body -u "$AUTH" -X POST "$KIBANA/api/saved_objects/_import?overwrite=true" \
  -H 'kbn-xsrf: true' -F file=@/elk/kibana/saved-objects.ndjson)
echo "$result"
echo "$result" | grep -q '"success":true' || { echo "import failed"; exit 1; }
echo "Kibana setup done"
