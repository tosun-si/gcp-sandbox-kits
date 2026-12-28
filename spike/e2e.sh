#!/bin/sh
# Run inside a sandbox composed with the gcp-auth kit: no manual setup, only what the kit provides.
echo "env: GSK_TOKEN=$GSK_TOKEN GCE_METADATA_HOST=$GCE_METADATA_HOST CLOUDSDK_AUTH_ACCESS_TOKEN_FILE=$CLOUDSDK_AUTH_ACCESS_TOKEN_FILE"
echo "metadata token: $(curl -s -H 'Metadata-Flavor: Google' http://$GCE_METADATA_HOST/computeMetadata/v1/instance/service-accounts/default/token)"
python3 -m venv /tmp/venv >/dev/null && /tmp/venv/bin/pip -q install google-cloud-bigquery google-cloud-storage >/dev/null 2>&1
/tmp/venv/bin/python - <<'PY'
import os
from google.cloud import bigquery, storage
bq = bigquery.Client(location="EU")
print("bq rows:", [tuple(r) for r in bq.query("SELECT id, v FROM gsk_spike_ro.t ORDER BY id").result()])
for label, fn in [("bq delete ro table", lambda: bq.delete_table("gsk_spike_ro.t")),
                  ("bq write scratch", lambda: bq.query("CREATE OR REPLACE TABLE gsk_spike_scratch.e2e AS SELECT 1 x").result())]:
    try:
        fn(); print(label + ": allowed")
    except Exception as e:
        print(label + ": denied (" + type(e).__name__ + ")")
gcs = storage.Client()
print("gcs read:", gcs.bucket(os.environ["GOOGLE_CLOUD_PROJECT"] + "-gsk-spike").blob("allowed/hello.txt").download_as_text().strip())
PY
echo "real token in the sandbox: $(grep -rIl 'ya29\.' / --exclude-dir=proc --exclude-dir=sys 2>/dev/null | wc -l) file(s), $(env | grep -c 'ya29\.') env var(s)"
