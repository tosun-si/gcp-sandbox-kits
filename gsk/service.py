"""The operations of gsk: one function each, ports as keyword-only arguments."""

from collections.abc import Callable
from datetime import datetime, timedelta
from functools import partial
from pathlib import PurePath

from gsk.core import doctor as checks
from gsk.core.audit import AuditEvent, AuditReport, audit_filter, collapse, service_account_project
from gsk.core.binding import SecretBinding, plan_bindings
from gsk.core.doctor import Check, Status
from gsk.core.errors import GskError
from gsk.core.profile import Profile, Target, new_profile
from gsk.ports import AuditLog, ProfileStore, SbxHost, SecretStore, TokenMinter


def add_profile(name: str, service_account: str, boundaries: tuple[str, ...] = (), *, store: ProfileStore) -> Profile:
    profile = new_profile(name, service_account, boundaries)
    store.save(profile)
    return profile


def list_profiles(*, store: ProfileStore) -> tuple[Profile, ...]:
    return store.list()


def token(name: str, target: Target, *, store: ProfileStore, minter: TokenMinter) -> str:
    """The token sbx injects for a target.

    For Cloud Storage, a profile with GCS boundaries gets a downscoped token; without boundaries, the storage token is
    the plain service account token, limited by the service account's IAM only.
    """
    profile = store.get(name)
    if target is Target.STORAGE and profile.gcs_boundaries:
        return minter.storage_token(profile)
    return minter.service_account_token(profile.service_account)


def bind(
    name: str,
    *,
    helper: PurePath,
    config_dir: PurePath,
    workspace: PurePath,
    refresh: str,
    sandbox: str | None,
    store: ProfileStore,
    minter: TokenMinter,
    secrets: SecretStore,
) -> tuple[SecretBinding, ...]:
    """Store the sbx secrets of a profile, after checking that its tokens can be minted."""
    profile = store.get(name)
    minter.service_account_token(profile.service_account)
    if profile.gcs_boundaries:
        minter.storage_token(profile)
    bindings = plan_bindings(
        profile, helper=helper, config_dir=config_dir, workspace=workspace, refresh=refresh, sandbox=sandbox
    )
    for binding in bindings:
        secrets.set_command_secret(binding)
    return bindings


def doctor(
    name: str | None,
    *,
    helper: PurePath,
    config_dir: PurePath,
    workspace: PurePath,
    store: ProfileStore,
    minter: TokenMinter,
    sbx: SbxHost,
) -> tuple[Check, ...]:
    """Check the host setup, from sbx to the tokens of one profile (or of every profile when no name is given).

    A failing check is reported, never raised, so that one problem does not hide the next ones.
    """
    found: list[Check] = [checks.check_paths(helper, config_dir, workspace)]
    version = sbx.version()
    found.append(checks.check_sbx_version(version))
    if version is not None:
        found += [_safely("kit sources", lambda: checks.check_kit_sources(sbx.kit_sources()))]
        found += [_safely("sbx secrets", lambda: checks.check_secrets(sbx.secret_names()))]
    found.append(_safely("host credentials", lambda: _host_credentials(minter)))
    if found[-1].status is Status.OK:
        found += _profile_checks(name, store=store, minter=minter)
    return tuple(found)


def _host_credentials(minter: TokenMinter) -> Check:
    minter.check_host_credentials()
    return Check("host credentials", Status.OK, "Application Default Credentials can get a token")


def _profile_checks(name: str | None, *, store: ProfileStore, minter: TokenMinter) -> list[Check]:
    try:
        profiles = (store.get(name),) if name else store.list()
    except GskError as exc:
        return [Check("profiles", Status.FAIL, str(exc))]
    if not profiles:
        return [Check("profiles", Status.FAIL, "no profile: run `gsk profile add <name> --sa <email>`")]
    return [_safely(f"profile {p.name}", partial(_profile_tokens, p, minter)) for p in profiles]


def _profile_tokens(profile: Profile, minter: TokenMinter) -> Check:
    minter.service_account_token(profile.service_account)
    if profile.gcs_boundaries:
        minter.storage_token(profile)
        return Check(f"profile {profile.name}", Status.OK, f"{profile.service_account}, downscoped storage token")
    return Check(f"profile {profile.name}", Status.OK, profile.service_account)


def _safely(name: str, run: Callable[[], Check]) -> Check:
    try:
        return run()
    except GskError as exc:
        return Check(name, Status.FAIL, str(exc))


def audit(
    name: str,
    window: timedelta,
    projects: tuple[str, ...] = (),
    limit: int = 200,
    *,
    store: ProfileStore,
    log: AuditLog,
    clock: Callable[[], datetime],
) -> AuditReport:
    """What the profile's service account did over the window, oldest first.

    By default the service account's own project is read; pass the other projects it works on. A project whose
    logs cannot be read raises: it is never reported as "nothing happened".
    """
    profile = store.get(name)
    scope = projects or (service_account_project(profile.service_account),)
    until = clock()
    since = until - window
    query = audit_filter(profile.service_account, since, until)
    events: list[AuditEvent] = []
    truncated = False
    for project in scope:
        found, more = log.events(project, query, limit)
        events += found
        truncated = truncated or more
    return AuditReport(
        service_account=profile.service_account,
        projects=scope,
        since=since,
        until=until,
        events=collapse(events),
        truncated=truncated,
    )
