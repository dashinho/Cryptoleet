#!/bin/sh
# One-shot setup of Elasticsearch (the "elk-setup" service in docker-compose.yml).
# Safe to run on every start: every call below creates or updates, never duplicates.
#
#   1. passwords for the built-in "kibana_system" user (Kibana uses it to talk to Elasticsearch)
#   2. a role and a user for Logstash that may ONLY write log indices
#   3. retention: an ILM policy that deletes each daily log index after 7 days
#   4. an index template: field types for cryptoleet-logs-* and which policy applies
#   5. archiving: a snapshot repository on the "log-archive" volume and an SLM policy that
#      copies the log indices there every night and keeps each copy for 30 days
set -eu

ES=http://elasticsearch:9200
AUTH="elastic:${ELASTIC_PASSWORD}"

# Calls the Elasticsearch API and fails the script on any HTTP error.
es() { # es METHOD PATH [JSON]
  if [ $# -ge 3 ]; then
    curl -sS --fail-with-body -u "$AUTH" -X "$1" "$ES$2" -H 'Content-Type: application/json' -d "$3"
  else
    curl -sS --fail-with-body -u "$AUTH" -X "$1" "$ES$2"
  fi
  echo
}

echo "waiting for Elasticsearch..."
until curl -s -u "$AUTH" "$ES/_cluster/health" | grep -q '"status":"\(green\|yellow\)"'; do sleep 2; done

# The archive volume is created empty and owned by root; Elasticsearch runs as uid 1000.
chown -R 1000:0 /archive

echo "1. kibana_system password"
es POST /_security/user/kibana_system/_password "{\"password\":\"${KIBANA_SYSTEM_PASSWORD}\"}"

echo "2. logstash_writer role and user (write log indices, nothing else)"
es PUT /_security/role/logstash_writer '{
  "cluster": ["monitor"],
  "indices": [{ "names": ["cryptoleet-logs-*"], "privileges": ["create_index", "create_doc", "auto_configure"] }]
}'
es PUT /_security/user/logstash_writer "{\"password\":\"${LOGSTASH_WRITER_PASSWORD}\",\"roles\":[\"logstash_writer\"]}"

echo "3. retention: delete log indices 7 days after they were created"
es PUT /_ilm/policy/cryptoleet-logs '{
  "policy": { "phases": {
    "hot":    { "actions": {} },
    "delete": { "min_age": "7d", "actions": { "delete": {} } }
  } }
}'

echo "4. index template for cryptoleet-logs-*"
es PUT /_index_template/cryptoleet-logs '{
  "index_patterns": ["cryptoleet-logs-*"],
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "index.lifecycle.name": "cryptoleet-logs"
    },
    "mappings": {
      "properties": {
        "@timestamp":     { "type": "date" },
        "service":        { "type": "keyword" },
        "level":          { "type": "keyword" },
        "message":        { "type": "text", "fields": { "keyword": { "type": "keyword", "ignore_above": 256 } } },
        "container_name": { "type": "keyword" },
        "room":           { "type": "keyword" },
        "http": { "properties": {
          "method": { "type": "keyword" }, "path": { "type": "keyword" },
          "status": { "type": "integer" }, "duration_ms": { "type": "float" },
          "site": { "type": "keyword" } } },
        "client": { "properties": { "ip": { "type": "keyword" } } },
        "error":  { "properties": { "message": { "type": "text" } } },
        "judge":  { "properties": {
          "verdict": { "type": "keyword" }, "queue": { "type": "keyword" },
          "kind": { "type": "keyword" }, "duration_ms": { "type": "float" } } },
        "alert":  { "properties": {
          "status": { "type": "keyword" }, "summary": { "type": "text" },
          "labels": { "type": "flattened" }, "started_at": { "type": "date" } } },
        "log":    { "type": "flattened" }
      }
    }
  }
}'

echo "5. archiving: snapshot repository and nightly snapshot policy"
es PUT /_snapshot/log-archive '{ "type": "fs", "settings": { "location": "/usr/share/elasticsearch/archive", "compress": true } }'
es PUT /_slm/policy/nightly-log-archive '{
  "schedule": "0 30 1 * * ?",
  "name": "<logs-{now/d}-snapshot>",
  "repository": "log-archive",
  "config": { "indices": ["cryptoleet-logs-*"], "include_global_state": false },
  "retention": { "expire_after": "30d", "min_count": 1, "max_count": 60 }
}'

echo "Elasticsearch setup done"
