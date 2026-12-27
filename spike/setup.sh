#!/usr/bin/env bash
# Phase 0 spike: test resources. Usage: PROJECT=<id> ./spike/setup.sh
set -euo pipefail
: "${PROJECT:?}"
SA_NAME=gsk-spike
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
ME="$(gcloud config get-value account)"
BUCKET="${PROJECT}-gsk-spike"

gcloud iam service-accounts describe "$SA" --project "$PROJECT" >/dev/null 2>&1 \
  || gcloud iam service-accounts create "$SA_NAME" --project "$PROJECT" --display-name "gcp-sandbox-kits spike"
gcloud iam service-accounts add-iam-policy-binding "$SA" --project "$PROJECT" \
  --member "user:${ME}" --role roles/iam.serviceAccountTokenCreator --condition=None >/dev/null
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member "serviceAccount:${SA}" --role roles/bigquery.jobUser --condition=None >/dev/null

bq --project_id "$PROJECT" show gsk_spike_ro >/dev/null 2>&1 || bq --project_id "$PROJECT" mk --location EU gsk_spike_ro
bq --project_id "$PROJECT" show gsk_spike_scratch >/dev/null 2>&1 || bq --project_id "$PROJECT" mk --location EU gsk_spike_scratch
bq --project_id "$PROJECT" query --use_legacy_sql=false --location EU \
  "CREATE OR REPLACE TABLE gsk_spike_ro.t AS SELECT 1 AS id, 'a' AS v UNION ALL SELECT 2, 'b'" >/dev/null
# Dataset-level IAM through SQL DCL (bq add-iam-policy-binding needs allowlisting)
bq --project_id "$PROJECT" query --use_legacy_sql=false --location EU \
  "GRANT \`roles/bigquery.dataViewer\` ON SCHEMA gsk_spike_ro TO 'serviceAccount:${SA}'" >/dev/null
bq --project_id "$PROJECT" query --use_legacy_sql=false --location EU \
  "GRANT \`roles/bigquery.dataEditor\` ON SCHEMA gsk_spike_scratch TO 'serviceAccount:${SA}'" >/dev/null

gcloud storage buckets describe "gs://${BUCKET}" >/dev/null 2>&1 \
  || gcloud storage buckets create "gs://${BUCKET}" --project "$PROJECT" --location EU --uniform-bucket-level-access
echo allowed | gcloud storage cp - "gs://${BUCKET}/allowed/hello.txt"
echo denied  | gcloud storage cp - "gs://${BUCKET}/denied/hello.txt"
gcloud storage buckets add-iam-policy-binding "gs://${BUCKET}" \
  --member "serviceAccount:${SA}" --role roles/storage.objectViewer >/dev/null

echo "SA=${SA}"
echo "BUCKET=${BUCKET}"
