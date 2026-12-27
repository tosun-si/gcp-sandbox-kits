# gcp-sandbox-kits

Docker Sandbox Kits and a host-side token helper to let a coding agent work on BigQuery and Cloud Storage from a Docker Sandbox, without a long-lived Google Cloud credential in the microVM.

## Description

A coding agent running on a laptop uses the developer's Application Default Credentials, often with wide rights on several projects. This project runs the agent in a [Docker Sandbox](https://docs.docker.com/ai/sandboxes/) instead, composed with:

- `gcp-auth`: a mixin kit that gives the agent a dedicated service account's identity, through tokens minted on the host by the `gsk` helper and refreshed by sbx, downscoped with Credential Access Boundaries for Cloud Storage;
- `bigquery`: a mixin kit with the BigQuery CLI and its network policy.

It does not install the Google Cloud CLIs as its main value (community kits already do): its value is the authentication and the least-privilege access.

**Status: pre-MVP.** The `gsk` token helper works; the kits are not published yet. The plan is in
[docs/brief.md](docs/brief.md) and the spike results in [docs/spike.md](docs/spike.md).

## Getting started

### Prerequisites

- [Docker Sandboxes](https://docs.docker.com/ai/sandboxes/) (`sbx` CLI), signed in with `sbx login`
- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), with Application Default Credentials:
  `gcloud auth application-default login`
- [uv](https://docs.astral.sh/uv/)
- A service account for the sandbox, and `roles/iam.serviceAccountTokenCreator` on it for your account

### Installation

Install `gsk` as a tool, outside any workspace a sandbox mounts (`gsk bind` refuses a path inside the current
directory):

```bash
uv tool install git+https://github.com/tosun-si/gcp-sandbox-kits
```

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

`gsk token dev [--target storage]` prints a token, to check a profile.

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

## License

[Apache License 2.0](LICENSE).
