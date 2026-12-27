# gcp-sandbox-kits

Docker Sandbox Kits and a host-side token broker to let a coding agent work on BigQuery and Cloud Storage from a Docker Sandbox, without a long-lived Google Cloud credential in the microVM.

## Description

A coding agent running on a laptop uses the developer's Application Default Credentials, often with wide rights on several projects. This project runs the agent in a [Docker Sandbox](https://docs.docker.com/ai/sandboxes/) instead, composed with:

- `gcp-auth`: a mixin kit that gives the agent a dedicated service account's identity, through tokens minted and refreshed on the host by the `gsk` broker, downscoped with Credential Access Boundaries for Cloud Storage;
- `bigquery`: a mixin kit with the BigQuery CLI and its network policy.

It does not install the Google Cloud CLIs as its main value (community kits already do): its value is the authentication and the least-privilege access.

**Status: pre-MVP.** Nothing runs yet. The plan and the open questions are in [docs/brief.md](docs/brief.md); the first step is the phase 0 spike.

## Getting started

### Prerequisites

- [Docker Sandboxes](https://docs.docker.com/ai/sandboxes/) (`sbx` CLI)
- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), logged in with `gcloud auth application-default login`
- A Google Cloud test project where you can create a service account and grant yourself `roles/iam.serviceAccountTokenCreator` on it

### Usage

Not available yet: see the phases in [docs/brief.md](docs/brief.md).

## License

[Apache License 2.0](LICENSE).
