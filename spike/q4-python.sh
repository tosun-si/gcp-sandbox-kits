#!/bin/sh
# Run inside the sandbox: google-cloud-bigquery through google.auth.default(), no code change.
set -e
# Usage: PROJECT=<id> PLACEHOLDER=<sentinel of the sbx secret> sh q4-python.sh
: "${PROJECT:?}" "${PLACEHOLDER:?}"
python3 -m venv /tmp/venv >/dev/null && /tmp/venv/bin/pip -q install google-cloud-bigquery >/dev/null 2>&1
GSK_PLACEHOLDER="$PLACEHOLDER" GSK_PROJECT="$PROJECT" GSK_SA_EMAIL="gsk-spike@$PROJECT.iam.gserviceaccount.com" \
  python3 /tmp/fake_metadata.py > /tmp/metadata.log 2>&1 &
sleep 1
export GCE_METADATA_HOST=127.0.0.1:8099 GCE_METADATA_IP=127.0.0.1:8099 GOOGLE_CLOUD_PROJECT="$PROJECT"
/tmp/venv/bin/python - <<'PY'
import google.auth
from google.cloud import bigquery
creds, project = google.auth.default()
print("credentials:", type(creds).__module__ + "." + type(creds).__name__, "project:", project)
client = bigquery.Client(location="EU")
print("rows:", [tuple(r) for r in client.query("SELECT id, v FROM gsk_spike_ro.t ORDER BY id").result()])
try:
    client.delete_table("gsk_spike_ro.t")
    print("delete: ALLOWED (unexpected)")
except Exception as e:
    print("delete denied:", type(e).__name__)
PY
echo "metadata paths called:"; sort -u /tmp/metadata.log
