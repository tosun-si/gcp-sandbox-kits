#!/bin/sh
# Run inside the sandbox: gcloud and bq with a placeholder token file.
export PATH="$HOME/google-cloud-sdk/bin:$PATH"
echo sbx-cs-Qi9JKuIThloocGS0 > /tmp/gcp-token
export CLOUDSDK_CORE_CUSTOM_CA_CERTS_FILE=/etc/ssl/certs/ca-certificates.crt
export CLOUDSDK_AUTH_ACCESS_TOKEN_FILE=/tmp/gcp-token CLOUDSDK_CORE_PROJECT=gb-poc-373711 CLOUDSDK_CORE_DISABLE_PROMPTS=1
echo "== bq query"; bq --location EU query --use_legacy_sql=false 'SELECT COUNT(*) c FROM gsk_spike_ro.t' 2>&1 | tail -4
echo "== bq rm (expect denied)"; bq rm -f -t gsk_spike_ro.t 2>&1 | tail -2
echo "== bq ls"; bq ls 2>&1 | tail -4
echo "== gcloud storage cat allowed"; gcloud storage cat gs://gb-poc-373711-gsk-spike/allowed/hello.txt 2>&1 | tail -2
echo "== gcloud storage ls"; gcloud storage ls gs://gb-poc-373711-gsk-spike/ 2>&1 | tail -3
