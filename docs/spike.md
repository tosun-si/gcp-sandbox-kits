# Phase 0 — spike results

Environment: `sbx` v0.57.0 (Homebrew), Docker 29.4.1, macOS arm64, global network policy `balanced`.
GCP test project `gb-poc-373711`, service account `gsk-spike@gb-poc-373711.iam.gserviceaccount.com`:
`roles/bigquery.jobUser` on the project, `dataViewer` on `gsk_spike_ro`, `dataEditor` on `gsk_spike_scratch`,
`storage.objectViewer` on the bucket `gb-poc-373711-gsk-spike`. Resources: `spike/setup.sh`. Run on 2026-12-27/28.

## Decision input: option A works, without a broker daemon

Every check of option A passed. The real token never enters the microVM, and `sbx` refreshes it itself.

## Findings

### `sbx` runs and refreshes the token command on the host

- `sbx secret set <service> --command <cmd> --refresh <duration>` and `sbx secret set-custom ... --command`
  store a **command** instead of a value. `sbx` runs it on the host, from a fresh temporary directory, and runs it
  again when the refresh duration is over (`on-demand` or a duration; `55m` by default for `sbx secret set`).
- The service name does not need to be a built-in one: `sbx secret set gcp --command ...` is accepted.
- The helper must be an absolute path outside any writable sandbox mount.

So the `gsk` broker of the brief shrinks to a **token helper**: `gsk token <profile>` prints a token of the dedicated
service account. For BigQuery alone, `gcloud auth print-access-token --impersonate-service-account=<sa>` is enough.
A helper is still needed for Credential Access Boundaries (GCS) and for profiles.

### The proxy terminates TLS with its own CA

The sandbox trusts the `Docker Sandboxes Proxy CA` through the system bundle
(`SSL_CERT_FILE` / `REQUESTS_CA_BUNDLE` = `/etc/ssl/certs/ca-certificates.crt`). `bq` ships its own CA bundle and
fails with `CERTIFICATE_VERIFY_FAILED` until `CLOUDSDK_CORE_CUSTOM_CA_CERTS_FILE=/etc/ssl/certs/ca-certificates.crt`.
`gcloud storage` and the Python client libraries work without it.

### A kit must be authorized to use a credential

A sandbox created with a third-party kit declaring `credential@1` (service `gcp`) is created, but the credential is
not injected until a **binding** authorizes it: `Note: no binding authorizes gcp — the credential was not injected.
Create a binding (re-run interactively, or edit ~/.config/sbx/credentials.yaml)`. This is a safety feature of `sbx`
to document in the README and the article.

### Docker's own `claude-vertex` kit uses the user's identity, for Vertex only

`claude-vertex` is a kit embedded in `sbx` (schema v2, not on Docker Hub: `docker.io/sbx/claude-vertex` returns 401).
It reserves the `vertex` credential service: an in-container ADC with sentinels, and the proxy intercepts the OAuth
refresh on `oauth2.googleapis.com`, refreshing host-side from the user's own ADC. Its allow list is only
`aiplatform.googleapis.com` and `oauth2.googleapis.com`; its comments exclude `storage.googleapis.com` and
`bigquery.googleapis.com` on purpose ("other GCP surfaces are out of scope").

So `gcp-auth` does not duplicate it: it covers the data surfaces Docker leaves out, with a dedicated service account
(least privilege) instead of the user's identity. The OAuth-interception pattern could be an alternative to the
command secret, but it refreshes the user's token, not a service account's: the command secret is the right fit.

### Private Artifact Registry kits

- `kit.allowedSources` must include the registry prefix: `sbx` refuses the kit otherwise and prints the
  `sbx settings set kit.allowedSources ...` command. A project prefix is enough
  (`europe-docker.pkg.dev/<project>/`).
- `sbx` pulls kits with the **host Docker credential store** (a `docker login` stored in the macOS keychain worked),
  or with its own registry secret (`sbx secret set --registry <host> --username oauth2accesstoken --password-stdin`,
  host-only by default).
- A registry secret **cannot be a command** (`--ref/--command cannot be combined with --registry`): an access token
  stored there expires after 1 hour. For a private registry, use the gcloud Docker credential helper on the host
  (`gcloud auth configure-docker europe-docker.pkg.dev`). For the open-source kits, publish to a **public**
  repository: no credential at all.

### Approving the credential of a kit

At `sbx create`, an interactive prompt asks `Approve these credentials?` (all / review each / no), then, per
credential, `Allow this API key's secret value to be sent to these domains?`. The answer is stored in
`~/.config/sbx/credentials.yaml` (mode 600): recreating the sandbox with the same kit did not prompt again.
With `--no-input` and no stored approval, the sandbox is created without the credential.

The sentinel the sandbox sees is the fixed string `proxy-managed`, not a random placeholder.

### Kit authoring pitfalls met

- `COPY --chmod=644` also applies the mode to the directory it creates: the directory is not traversable and the
  agent user gets `Permission denied`. Use `755` (or a separate `chmod`).
- A mixin sets environment variables through `args` with `env:` and a `default`: one argument per variable.
- A long-running helper (the metadata server) is a `startup` hook with `background: true`, not `nohup … &`.

### Base images

`dhi.io/*` images (used by the official examples as the mixin diff base) need an authenticated pull: 401 for an
anonymous BuildKit. The spike uses `debian:trixie-slim` as the diff base of a content-only mixin.

## Questions of the brief

| # | Question | Result |
|---|---|---|
| 1 | A refreshed secret reaches a running sandbox | ✅ In one continuous session (7 requests over 3 min, `--refresh 1m`), the host helper ran again every minute and every request returned 200. Updating a secret also prints `Applied secret updates to sandbox`. |
| 2 | The proxy replaces (not adds) the `Authorization` header | ✅ `Authorization: Bearer <placeholder>` is rewritten: BigQuery read 200, `DELETE` on the read-only dataset 403, write to the scratch dataset OK. The jobs run as `gsk-spike@…`. No `ya29.` token in the sandbox environment or filesystem. |
| 3 | `bq` / `gcloud storage` with the injected token; domains called | ✅ With `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE` (placeholder) and `CLOUDSDK_CORE_CUSTOM_CA_CERTS_FILE`: `bq query`, `bq ls` OK, `bq rm` denied by IAM, `gcloud storage cat/ls` OK. Runtime hosts: `bigquery.googleapis.com`, `storage.googleapis.com`. Blocked and harmless: `metadata.google.internal` (gcloud's GCE detection). |
| 4 | `google-cloud-bigquery` through a local fake metadata server | ✅ `spike/fake_metadata.py` serves only the placeholder. With `GCE_METADATA_HOST=127.0.0.1:8099` and `GCE_METADATA_IP`, `google.auth.default()` returns Compute Engine credentials; query OK, `delete_table` 403. Paths called: `/`, `.../service-accounts/default/?recursive=true`, `.../default/token`, `/project/project-id`. No code change needed in the client (so in BigTesty). |
| 5 | Docker Bake builds a kit | ✅ `docker buildx bake` with `dockerfile = "gcp-auth.yaml"` and a `docker-container` builder runs the `docker/sandbox-kit:3` frontend and exports the OCI image (`spike/docker-bake.hcl`). `sbx kit inspect ./kits/gcp-auth` reads it: mixin, v3, 2 allow rules, 1 credential, 1 proxy-managed env, 1 startup command. |
| 6 | `sbx run` accepts an Artifact Registry kit ref | ✅ After adding `europe-docker.pkg.dev/gb-poc-373711/` to `kit.allowedSources`, `sbx kit inspect` reads the multi-arch kit pushed by `buildx --push`. Needs a pull credential for a private repository (see above). |
| 7 | Namespace of the v3 base workloads | ✅ `docker.io/sbx/*` is v3 now: the `shell` agent resolves to `docker.io/sbx/shell` (Schema v3), and `docker.io/sbx/claude` is v3. The spec README ("`sbx/*` is the v2 line") is outdated. |
| — | End-to-end with the `gcp-auth` kit | ✅ `sbx create shell --kit ./kits/gcp-auth --kit-arg project=…`, binding approved once. With nothing set up by hand in the sandbox: `GSK_TOKEN`, the token file and the metadata server all hold `proxy-managed`; `google-cloud-bigquery` reads, `delete_table` on the read-only dataset is Forbidden, the write to the scratch dataset passes; `google-cloud-storage` reads the bucket. No `ya29.` token in any file or env var of the sandbox (`spike/e2e.sh`). |
