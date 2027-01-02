# Architecture — gcp-sandbox-kits

How gcp-sandbox-kits is built and why. Commands to install, run and deploy it are in the [README](README.md).

## Overview

A coding agent runs in a Docker Sandbox (a microVM) and calls Google Cloud APIs as a dedicated service account,
without any real Google credential inside the microVM. The host mints short-lived tokens with `gsk`, sbx stores the
command that mints them and refreshes it, and the sbx proxy swaps a sentinel for the real token on the way out. Inside
the sandbox, every client (gcloud, bq, the Google client libraries, BigTesty) only ever sees the sentinel.

```mermaid
flowchart LR
  subgraph host["Developer host (trusted)"]
    adc[("Application Default Credentials")]
    gsk["gsk token <profile>"]
    profiles[("~/.config/gsk profiles")]
    sbx["sbx: secrets gcp, gcp-storage<br/>+ egress proxy"]
  end
  subgraph vm["Docker Sandbox microVM (untrusted)"]
    agent["agent: claude, shell..."]
    meta["fake metadata server<br/>(gcp-auth kit)"]
    tokenfile[("sentinel token file")]
  end
  subgraph gcp["Google Cloud project"]
    iam("IAM Credentials API")
    apis("bigquery / storage.googleapis.com")
  end
  profiles -->|"service account, GCS boundaries"| gsk
  adc -->|"source credentials"| gsk
  gsk -->|"impersonate, 1 h token"| iam
  sbx -->|"runs every 45 min"| gsk
  agent -->|"reads sentinel"| meta
  agent -->|"reads sentinel"| tokenfile
  agent -->|"HTTPS, Bearer sentinel"| sbx
  sbx -->|"HTTPS, Bearer real token"| apis
```

## Components

**`gsk`** (the `gsk` package, published on PyPI as `gcp-sandbox-kits`). A host-side token helper, in the
`python-hexagonal-flat` layout. It owns the profiles (a service account and optional GCS boundaries, JSON files in
`~/.config/gsk`), mints tokens by impersonating the profile's service account from the host ADC
(`gsk token <profile> [--target storage]`), stores the sbx secrets as commands that run it (`gsk bind`), checks the
chain (`gsk doctor`) and reads what the service account did from the Cloud Audit Logs (`gsk audit`). It is not a
daemon and not a broker: it prints one token and exits. It never runs inside a sandbox.

**`kits/gcp-auth`** (mixin). Declares the two credentials (`gcp` on `bigquery.googleapis.com`, `gcp-storage` on
`storage.googleapis.com`) as proxy-managed, with their network policy. At startup it writes the sentinel token file
read by gcloud and bq (`CLOUDSDK_AUTH_ACCESS_TOKEN_FILE`) and starts `fake_metadata.py`, a local metadata server that
serves the sentinel to the client libraries (`GCE_METADATA_HOST`). It adds a `GCP.md` agent context telling the agent
not to authenticate. It installs no Google tool.

**`kits/bigquery`** (mixin). bq and gcloud from the Google Cloud CLI, pinned, with launchers that default their project
to the `gcp-auth` project, and the BigQuery network policy. No credential.

**`kits/bigtesty-tools`** (mixin). The BigTesty CLI in its own venv and Python, its Agent Skills bundled in the image
and declared with `agent-skill@1`, and a `BIGTESTY.md` agent context with the expected-results guardrail. No
credential and no `requires`: it authenticates through whatever kit serves the Google client libraries.

**`examples/sets/claude-bigtesty.yaml`** (set). Composes the Claude Code workload with the three mixins into one
reference. An example of composition, not a published artifact.

**`examples/terraform`**. The least-privilege side in Google Cloud: the service accounts, the datasets, the bucket,
the IAM bindings and the audit config.

## Data flow

The nominal path, from `gsk bind` to an API call:

```mermaid
sequenceDiagram
  participant dev as Developer
  participant gsk as gsk (host)
  participant sbx as sbx (host)
  participant agent as Agent (sandbox)
  participant api as Google API
  dev->>gsk: gsk bind <profile>
  gsk->>gsk: mint a token once, to check the profile
  gsk->>sbx: sbx secret set gcp / gcp-storage --command "gsk token ..." --refresh 45m
  agent->>api: request with Bearer <sentinel>, through the proxy
  sbx->>gsk: run the command (first use, then every 45 min)
  gsk-->>sbx: service account token (1 h), downscoped for gcp-storage
  sbx->>api: same request, Bearer <real token>
  api-->>agent: response
```

- **Refresh**: sbx reruns the command before the token expires and applies the new value to the running sandboxes;
  the clients inside keep the sentinel, so a long-lived client (an agent session, a BigQuery client object) never sees
  an expiry.
- **Failure**: when the host ADC expires or IAM refuses the impersonation, `gsk token` exits with a one-line reason
  and the proxied call fails with an authentication error. `gsk doctor` names the broken link.
- **Audit**: every call reaches Google as the service account, so the Cloud Audit Logs of its project hold what the
  agent did, refused calls included. `gsk audit` reads them with the developer's own credentials.

## Data and storage

- **Profiles**: one JSON file per profile in `GSK_CONFIG_DIR` (`~/.config/gsk` by default), written by
  `gsk profile add`. No token is ever written to disk by gsk.
- **sbx secrets**: stored by sbx on the host as commands, global or per sandbox (`gsk bind --sandbox`). Their value
  never leaves the host side of the proxy.
- **Inside the sandbox**: only the sentinel, in the token file, the `GSK_TOKEN` env var and the metadata server.
- **Google Cloud** (`examples/terraform`): a read-only dataset, a scratch dataset whose tables expire, a bucket that
  profiles narrow by prefix, and, with `bigtesty = true`, a service account that owns the ephemeral datasets it
  creates.

## Design decisions

- **The token helper is a command that sbx runs, not a broker.** sbx already stores a command secret and refreshes it
  on a schedule, so gsk needs no long-running process, no socket and no state. The cost: the refresh cadence is sbx's,
  and gsk must be at an absolute path outside every workspace a sandbox mounts, or the agent could replace it.
- **Two secrets, not one.** Credential Access Boundaries only apply to Cloud Storage, and BigQuery rejects a
  downscoped token. `gcp` carries the plain service account token, `gcp-storage` the downscoped one; each is
  injected on its own domain only.
- **A fake metadata server inside the sandbox.** The Google client libraries read neither the gcloud token file nor
  an env var: without a metadata server, `google.auth.default()` fails. The server serves the sentinel only, so it
  holds nothing worth stealing.
- **Impersonation, never keys.** The host's own identity only needs `roles/iam.serviceAccountTokenCreator` on the
  service account. Nothing to rotate, nothing to leak from the sandbox.
- **Mixins, not a workload.** The kits add Google Cloud to any agent the user already runs (Claude Code, Codex, a
  shell) and compose with each other; a set shows one composition without making it the only one.
- **BigTesty skills bundled in the image.** The agent's skill directory belongs to sbx, so the kit declares the skills
  and sbx links them, for any agent, with the skills of the exact BigTesty version the kit ships.
- **Pinned everything.** The Kit spec is experimental: the `docker/sandbox-kit` frontend, the base images, the Google
  Cloud CLI archive, BigTesty and its dependencies are pinned by version and digest or hash, and a weekly workflow
  builds the kits with the latest frontend and schema to see a spec change coming.

## Constraints and invariants

- **No real Google credential enters the microVM**: no ADC, no key, no refresh token, no access token. The proxy
  holds the token; the sandbox holds sentinels.
- **A token is injected only on the domains its kit declares** (`bigquery.googleapis.com`, `storage.googleapis.com`),
  each also in the network policy. Every domain is listed explicitly.
- **The service account is the boundary.** The sandbox can do everything the profile's service account can, for the
  life of the token: its IAM roles, and the GCS boundaries of the profile, are the real limits.
- **`gsk` runs from a path the sandbox cannot write.** `gsk bind` refuses a helper inside the current directory and
  `gsk doctor` checks it.

## Limitations

- Only the APIs on the kits' injection lists work from the sandbox. Another Google API needs its domain in a kit (a
  regional endpoint, such as Vertex AI's, needs one entry per region).
- A token stays valid for up to an hour after it is minted: removing a role or a binding takes effect at the next
  refresh, not at once.
- The sandbox can call the declared APIs with any request the service account may make: the kits allow domains, not
  methods or resources. Least privilege lives in IAM.
- Cloud Storage access is narrowed by prefix and role only; BigQuery access by dataset IAM only.
