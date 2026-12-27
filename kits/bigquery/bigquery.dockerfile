# syntax=docker/dockerfile:1
ARG DEBIAN=debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979

FROM ${DEBIAN} AS download
ARG TARGETARCH
ARG CLOUD_SDK_VERSION=596.0.2
ARG SHA256_arm64=30a6304684631dde78e612c28a341bb96428b88a119f988f026e5ed8c4212868
ARG SHA256_amd64=afa23b16c3c9fafd20eaab4b538d945584d8d5696adcd4a4183f0cc878ca974b
ADD --checksum=sha256:${SHA256_arm64} \
    https://dl.google.com/dl/cloudsdk/channels/rapid/downloads/google-cloud-cli-${CLOUD_SDK_VERSION}-linux-arm.tar.gz /tmp/sdk-arm64.tar.gz
ADD --checksum=sha256:${SHA256_amd64} \
    https://dl.google.com/dl/cloudsdk/channels/rapid/downloads/google-cloud-cli-${CLOUD_SDK_VERSION}-linux-x86_64.tar.gz /tmp/sdk-amd64.tar.gz
RUN tar -xzf /tmp/sdk-${TARGETARCH}.tar.gz -C /opt \
 && rm -rf /opt/google-cloud-sdk/.install/.backup

# The final stage is the diff base: the overlay is the SDK and its launchers.
# The launchers default the gcloud/bq project to GOOGLE_CLOUD_PROJECT (set by the gcp-auth kit): gcloud keeps its
# properties in a SQLite store, so a config file written at startup is not read.
FROM ${DEBIAN}
COPY --from=download /opt/google-cloud-sdk /opt/google-cloud-sdk
COPY --chmod=755 <<'EOF' /usr/local/bin/bq
#!/bin/sh
[ -n "${CLOUDSDK_CORE_PROJECT:-}" ] || [ -z "${GOOGLE_CLOUD_PROJECT:-}" ] || export CLOUDSDK_CORE_PROJECT="$GOOGLE_CLOUD_PROJECT"
exec /opt/google-cloud-sdk/bin/bq "$@"
EOF
COPY --chmod=755 <<'EOF' /usr/local/bin/gcloud
#!/bin/sh
[ -n "${CLOUDSDK_CORE_PROJECT:-}" ] || [ -z "${GOOGLE_CLOUD_PROJECT:-}" ] || export CLOUDSDK_CORE_PROJECT="$GOOGLE_CLOUD_PROJECT"
exec /opt/google-cloud-sdk/bin/gcloud "$@"
EOF
