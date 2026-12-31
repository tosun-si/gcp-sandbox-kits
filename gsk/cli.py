"""gsk: mint Google Cloud tokens on the host for Docker Sandboxes, and bind them to the sbx secrets."""

import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer

from gsk.core.doctor import healthy
from gsk.core.errors import GskError
from gsk.core.profile import Target
from gsk.settings import Settings
from gsk.wiring import Services, host_services

app = typer.Typer(
    name="gsk",
    help="Google Cloud tokens for Docker Sandboxes: minted on the host, injected by the sbx proxy.",
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,
)
profile_app = typer.Typer(no_args_is_help=True, help="Manage the profiles: a service account and its GCS boundaries.")
app.add_typer(profile_app, name="profile")


_config_dir: Path | None = None


def services() -> Services:  # monkeypatched in tests
    settings = Settings(config_dir=_config_dir) if _config_dir else Settings()
    return host_services(settings, _helper_path())


@app.callback()
def main(
    config_dir: Annotated[
        Path | None,
        typer.Option("--config-dir", envvar="GSK_CONFIG_DIR", file_okay=False, help="Profile directory."),
    ] = None,
) -> None:
    """Google Cloud tokens for Docker Sandboxes."""
    global _config_dir
    _config_dir = config_dir


def _helper_path() -> Path:
    """The absolute path of this gsk executable, the one sbx will run."""
    found = shutil.which(sys.argv[0]) or sys.argv[0]
    return Path(found).resolve()


@profile_app.command("add")
def profile_add(
    name: Annotated[str, typer.Argument(help="Profile name, e.g. bigquery-dev.")],
    service_account: Annotated[str, typer.Option("--sa", help="Service account the sandbox acts as.")],
    gcs_boundary: Annotated[
        list[str] | None,
        typer.Option(
            "--gcs-boundary",
            help="Limit the storage token: gs://<bucket>[/<prefix>]:roles/storage.<role>. Repeatable.",
        ),
    ] = None,
) -> None:
    """Create or replace a profile."""
    profile = services().add_profile(name, service_account, tuple(gcs_boundary or ()))
    typer.echo(f"saved profile {profile.name} ({profile.service_account})", err=True)


@profile_app.command("list")
def profile_list() -> None:
    """List the profiles."""
    for profile in services().list_profiles():
        boundaries = ", ".join(f"gs://{b.bucket}/{b.prefix}:{b.role}" for b in profile.gcs_boundaries) or "-"
        typer.echo(f"{profile.name}\t{profile.service_account}\t{boundaries}")


@app.command()
def token(
    name: Annotated[str, typer.Argument(help="Profile name.")],
    target: Annotated[Target, typer.Option(help="API the token is for.")] = Target.DEFAULT,
) -> None:
    """Print an access token of the profile's service account. This is the command sbx runs on the host."""
    typer.echo(services().token(name, target))


@app.command()
def bind(
    name: Annotated[str, typer.Argument(help="Profile name.")],
    refresh: Annotated[str, typer.Option(help="How often sbx mints a new token (tokens live 1 hour).")] = "45m",
    sandbox: Annotated[str | None, typer.Option(help="Bind for one sandbox only (default: all sandboxes).")] = None,
) -> None:
    """Store the gcp and gcp-storage sbx secrets of a profile, as commands that sbx runs on the host."""
    bindings = services().bind(name, Path.cwd().resolve(), refresh, sandbox)
    for binding in bindings:
        typer.echo(f"sbx secret {binding.service}: `{binding.command}` every {binding.refresh}", err=True)


@app.command()
def doctor(
    name: Annotated[str | None, typer.Argument(help="Profile to check (default: every profile).")] = None,
) -> None:
    """Check the host setup: gsk path, sbx, allowed kit sources, sbx secrets, host credentials and profile tokens."""
    checks = services().doctor(name, Path.cwd().resolve())
    width = max(len(check.name) for check in checks)
    for check in checks:
        typer.echo(f"{check.status.value:<4}  {check.name:<{width}}  {check.detail}")
    if not healthy(checks):
        raise typer.Exit(1)


def run() -> None:
    try:
        app()
    except GskError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise SystemExit(1) from exc
