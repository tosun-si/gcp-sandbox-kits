#!/bin/sh
# Run inside the sandbox: BigQuery REST with the placeholder in the Authorization header.
# Usage: PROJECT=<id> PLACEHOLDER=<sentinel of the sbx secret> sh q2-bq.sh
P="${PLACEHOLDER:?}" PROJECT="${PROJECT:?}"
echo "env GCP_ACCESS_TOKEN=${GCP_ACCESS_TOKEN:-unset}"
q() { curl -s -H "Authorization: Bearer $P" -H "Content-Type: application/json" -X POST \
  "https://bigquery.googleapis.com/bigquery/v2/projects/$PROJECT/queries" -d "$1"; }
echo "read ro:"; q '{"query":"SELECT COUNT(*) c FROM gsk_spike_ro.t","useLegacySql":false,"location":"EU"}' | head -c 400; echo
echo "delete ro table:"; curl -s -o /dev/null -w "%{http_code}\n" -H "Authorization: Bearer $P" -X DELETE \
  "https://bigquery.googleapis.com/bigquery/v2/projects/$PROJECT/datasets/gsk_spike_ro/tables/t"
echo "write scratch:"; q '{"query":"CREATE OR REPLACE TABLE gsk_spike_scratch.w AS SELECT 1 x","useLegacySql":false,"location":"EU"}' | grep -o '"jobComplete": *[a-z]*\|"message": *"[^"]*"' | head -2
echo "tokeninfo (does the proxy also inject on oauth2?):"; curl -s -o /dev/null -w "%{http_code}\n" "https://oauth2.googleapis.com/tokeninfo?access_token=$P"
