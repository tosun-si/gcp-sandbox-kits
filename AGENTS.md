<!-- agents-md-manager:start — managed section, do not edit by hand -->
# gcp-sandbox-kits — Project context

> Project-level context for AI coding agents (GitHub Copilot, Claude Code,
> Cursor…). **Conventions live in the referenced skills; this file only holds what
> is NOT in a skill and NOT derivable from code.**

## Identity

- **Domain**: open-source tooling — Docker Sandboxes on Google Cloud
- **Project**: gcp-sandbox-kits
- **Purpose**: Docker Sandbox Kits (v3) and a host-side token helper (`gsk`) that let a coding agent work on BigQuery and GCS from a sandbox, with a dedicated service account and no long-lived credential in the microVM
- **Repo layout**: standalone repo — kits, the `gsk` Python CLI, Terraform examples

## Conventions — source of truth (referenced, NOT copied)

This repo follows these catalog skills. Change a convention there, not here:

- `python-hexagonal-flat` — layout of the `gsk` helper (core, ports, adapters, thin CLI)
- `python-typer-cli` — the `gsk` command line
- `python-uv-direnv` / `direnv-local-env` — uv project and local environment
- `python-pydantic-settings` — `gsk` settings
- `python-typing-models` / `python-functional-style` — typing and code style
- `unit-test-given-when-then` — gsk tests, with fakes for `sbx` and `google-auth`
- `docker-bake-cache` / `docker-image-conventions` — building the kits
- `cloud-run-cicd-gha` — only its Workload Identity Federation and Artifact Registry parts (no Cloud Run here)
- `readme-manager` / `architecture-md-manager` — README and ARCHITECTURE
- `commit-open-source` / `tag-opensource` — commits and releases

## Project specifics (not in any skill, not derivable from code)

- **Tracker**: none yet
- **Cloud projects**: dev=none yet · prd=none yet
- **Service accounts**: none yet
- **Non-obvious decisions**: the design and its reasons are in `ARCHITECTURE.md`; the plan, the open questions and the phases in `docs/brief.md` (French). Phase 0 is done (`docs/spike.md`): option A was chosen on 2026-12-28. `sbx` runs a host command for the `gcp` secret and refreshes it, so `gsk` is a token helper, not a broker; no real token enters the sandbox. Two sbx secrets: `gcp` (service account token, BigQuery and the other APIs) and `gcp-storage` (downscoped by Credential Access Boundaries, which only Cloud Storage accepts). Kits are published on Docker Hub under `groupbees` (`docker.io/groupbees/sbx-kit-*`, an allowed source by default in sbx), like the other open-source artifacts of the author; the code stays under `tosun-si`. The Kit spec is experimental: pin the `docker/sandbox-kit:3` frontend, the `sbx` version and every tool version. The `bigtesty-tools` kit is incubated here and moves to the `bigtesty` repository, released with it, once the phase 2 acceptance criteria of the brief pass.

## Docs in sync

When a change makes one of these docs stale or incomplete, update it **in the same
PR**; leave the others untouched:

- `README.md` — install, configuration, run, test or deploy steps changed (`readme-manager`)
- `ARCHITECTURE.md` — a component, data flow, store, source, consumer or constraint changed (`architecture-md-manager`); create it only when that skill says so
- `AGENTS.md` — a project specific above changed (`agents-md-manager`)
<!-- agents-md-manager:end -->

<!-- Free zone — add durable, project-specific notes below. -->
<!-- Keep code-derivable facts (structure, deps, schedule) OUT. -->
