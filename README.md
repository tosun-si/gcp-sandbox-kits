# gcp-sandbox-kits

[![ci](https://github.com/tosun-si/gcp-sandbox-kits/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tosun-si/gcp-sandbox-kits/actions/workflows/ci.yml) [![release](https://img.shields.io/github/v/release/tosun-si/gcp-sandbox-kits)](https://github.com/tosun-si/gcp-sandbox-kits/releases) [![gcp-auth kit](https://img.shields.io/docker/v/groupbees/sbx-kit-gcp-auth?sort=semver&label=gcp-auth%20kit&logo=docker)](https://hub.docker.com/r/groupbees/sbx-kit-gcp-auth) [![bigquery kit](https://img.shields.io/docker/v/groupbees/sbx-kit-bigquery?sort=semver&label=bigquery%20kit&logo=docker)](https://hub.docker.com/r/groupbees/sbx-kit-bigquery) [![bigtesty-tools kit](https://img.shields.io/docker/v/groupbees/sbx-kit-bigtesty-tools?sort=semver&label=bigtesty-tools%20kit&logo=docker)](https://hub.docker.com/r/groupbees/sbx-kit-bigtesty-tools) [![PyPI](https://img.shields.io/pypi/v/gcp-sandbox-kits?label=gsk%20on%20PyPI&logo=pypi&logoColor=white)](https://pypi.org/project/gcp-sandbox-kits/) [![license](https://img.shields.io/github/license/tosun-si/gcp-sandbox-kits)](https://github.com/tosun-si/gcp-sandbox-kits/blob/main/LICENSE)

Docker Sandbox Kits and a host-side token helper to let a coding agent work on BigQuery and Cloud Storage from a Docker Sandbox, without a long-lived Google Cloud credential in the microVM.

## Description

A coding agent running on a laptop uses the developer's Application Default Credentials, often with wide rights on several projects. This project runs the agent in a [Docker Sandbox](https://docs.docker.com/ai/sandboxes/) instead, composed with:

- `gcp-auth`: a mixin kit that gives the agent a dedicated service account's identity, through tokens minted on the host by the `gsk` helper and refreshed by sbx, downscoped with Credential Access Boundaries for Cloud Storage;
- `bigquery`: a mixin kit with the BigQuery CLI and its network policy.
- `bigtesty-tools`: a mixin kit with the [BigTesty](https://github.com/tosun-si/bigtesty) CLI and its Agent Skills, for an
  agent that writes and fixes BigQuery tests, BigTesty checking them on the real BigQuery.

It does not install the Google Cloud CLIs as its main value (community kits already do): its value is the authentication and the least-privilege access.

**Status: early.** The kits are published on Docker Hub and signed with cosign, `gsk` on PyPI. How it works and why
is in [ARCHITECTURE.md](ARCHITECTURE.md); the plan is in [docs/brief.md](docs/brief.md) and the spike results in
[docs/spike.md](docs/spike.md).

## Getting started

### Prerequisites

- [Docker Sandboxes](https://docs.docker.com/ai/sandboxes/) (`sbx` CLI), signed in with `sbx login`
- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), with Application Default Credentials:
  `gcloud auth application-default login`
- [uv](https://docs.astral.sh/uv/)
- A service account for the sandbox, and `roles/iam.serviceAccountTokenCreator` on it for your account: the
  [Terraform example](#google-cloud-setup) creates them

### Installation

Install `gsk` as a tool, outside any workspace a sandbox mounts (`gsk bind` refuses a path inside the current
directory):

```bash
uv tool install gcp-sandbox-kits
```

### Google Cloud setup

[`examples/terraform`](examples/terraform) creates the least-privilege side: a service account, a dataset it
reads, a scratch dataset whose tables expire, a bucket, and for you the token creator role and the private log
viewer role that `gsk audit` needs (Terraform >= 1.9):

```bash
cd examples/terraform && cp terraform.tfvars.example terraform.tfvars
```

```bash
terraform init && terraform apply
```

The `gsk_profile_add` output is the command that creates the matching `gsk` profile.
Set `gcs_data_access_logs = true` to also log the agent's object reads and writes: BigQuery logs its Data Access
by default, Cloud Storage does not. It replaces the project's audit config of `storage.googleapis.com`.
Set `bigtesty = true` for the service account of the `bigtesty-tools` kit (`roles/bigquery.user`: it creates the
ephemeral datasets of the tests and deletes them); `gsk_profile_add_bigtesty` is its profile command.

### Usage

Create a profile: the service account the sandbox acts as, and optionally the GCS prefixes its storage token is
limited to (Credential Access Boundaries):

```bash
gsk profile add dev --sa sandbox-agent@my-project.iam.gserviceaccount.com \
  --gcs-boundary "gs://my-bucket/allowed/:roles/storage.objectViewer"
```

Bind it to the sbx secrets `gcp` (BigQuery and the other APIs) and `gcp-storage` (Cloud Storage). sbx then runs
`gsk token` on the host and refreshes the token; the sandbox only sees a sentinel:

```bash
gsk bind dev
```

Check the setup: the gsk path sbx runs, the sbx version, the allowed kit sources, the stored secrets, the host
credentials and the tokens of each profile (`roles/iam.serviceAccountTokenCreator`). It exits with 1 on a failure:

```bash
gsk doctor
```

`gsk token dev [--target storage]` prints a token, to check a profile.

Run an agent with the published kits. `sbx` asks once to approve the `gcp` and `gcp-storage` credentials of the
`gcp-auth` kit:

```bash
sbx run claude --kit docker.io/groupbees/sbx-kit-gcp-auth:0.5.0 \
  --kit docker.io/groupbees/sbx-kit-bigquery:0.5.0 --kit-arg project=my-project .
```

From a clone, `--kit ./kits/gcp-auth --kit ./kits/bigquery` runs the kits of the working tree.

See what the agent did, from the Cloud Audit Logs of the service account's project (`--project` for others). Calls
refused by IAM show as `denied`; `--format json` for a script:

```bash
gsk audit dev --since 2h
```

| Kit | Gives the sandbox |
|-----|-------------------|
| [`gcp-auth`](kits/gcp-auth/gcp-auth.yaml) | The `gcp` and `gcp-storage` credentials, injected on `bigquery.googleapis.com` and `storage.googleapis.com`; a sentinel token file for gcloud and bq; a local metadata server for the client libraries. Argument: `project` |
| [`bigquery`](kits/bigquery/bigquery.yaml) | `bq` and `gcloud` (Google Cloud CLI 596.0.2), defaulting to the `gcp-auth` project |
| [`bigtesty-tools`](kits/bigtesty-tools/bigtesty-tools.yaml) | The [BigTesty](https://github.com/tosun-si/bigtesty) CLI (1.4.1), its Agent Skills, and the rule that an expected result is never rewritten to fit a wrong SQL. No credential: compose with `gcp-auth`. Arguments: `project`, `location` |

An agent that writes and fixes BigTesty tests, on [`examples/bigtesty`](examples/bigtesty), with the BigTesty
profile bound (`gsk bind <name>-bt`):

```bash
sbx run claude --kit docker.io/groupbees/sbx-kit-gcp-auth:0.5.0 --kit docker.io/groupbees/sbx-kit-bigquery:0.5.0 \
  --kit docker.io/groupbees/sbx-kit-bigtesty-tools:0.5.0 --kit-arg project=my-project --kit-arg location=EU examples/bigtesty
```

[`examples/sets/claude-bigtesty.yaml`](examples/sets/claude-bigtesty.yaml) composes the same kits into one reference,
to build and push under your own namespace.

### Configuration

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GSK_CONFIG_DIR` | no | `~/.config/gsk` | Profile directory, also `--config-dir`; must be outside any sandbox workspace |
| `GSK_SBX_COMMAND` | no | `sbx` | sbx executable |

## Development

```bash
uv sync
```

```bash
uv run pytest
```

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy
```

Build the kits for amd64 and arm64 (the kit frontend needs a `docker-container` builder):

```bash
docker buildx create --name kit-builder --driver docker-container --bootstrap
```

```bash
docker buildx bake --builder kit-builder -f docker-bake.hcl --set '*.output=type=cacheonly'
```

CI also validates the kit manifests against the Kit spec JSON schema (pinned to a commit). Every Monday,
[`spec-watch`](.github/workflows/spec-watch.yml) builds them with the latest `docker/sandbox-kit:3` frontend and the
schema of main, and opens an issue when the spec has changed under them.

## Release

A `v*` tag publishes the kits and `gsk` (`.github/workflows/release.yml`):

| Step | Result |
|------|--------|
| Version check | the tag must match `version` in `pyproject.toml` and in every kit |
| Bake, amd64 and arm64 | `docker.io/groupbees/sbx-kit-{gcp-auth,bigquery,bigtesty-tools}:<version>` |
| Signature | cosign keyless, by digest, with the GitHub OIDC identity of the workflow |
| PyPI | `gcp-sandbox-kits` (the `gsk` command), through Trusted Publishing, with its attestations |
| GitHub Release | the tag message, then the merged pull requests |

The kits job runs in the `release` environment, which holds the `DOCKERHUB_TOKEN` secret (a Docker Hub access token
with read and write access) and the `DOCKERHUB_USERNAME` variable. The PyPI job runs in the `pypi` environment, with no
secret: PyPI trusts the workflow through OIDC. Verify a kit:

```bash
cosign verify docker.io/groupbees/sbx-kit-gcp-auth:<version> \
  --certificate-identity-regexp '^https://github.com/tosun-si/gcp-sandbox-kits/.github/workflows/release.yml@refs/tags/v' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

## License

[Apache License 2.0](LICENSE).
