"""The only module that builds adapters: lazily, so `gsk --help` imports no Google library."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import PurePath

from gsk import service
from gsk.core.audit import AuditReport
from gsk.core.binding import SecretBinding
from gsk.core.doctor import Check
from gsk.core.profile import Profile, Target
from gsk.ports import AuditLog, ProfileStore, SbxHost, SecretStore, TokenMinter
from gsk.settings import Settings


@dataclass(frozen=True, slots=True)
class Services:
    add_profile: Callable[[str, str, tuple[str, ...]], Profile]
    list_profiles: Callable[[], tuple[Profile, ...]]
    token: Callable[[str, Target], str]
    bind: Callable[[str, PurePath, str, str | None], tuple[SecretBinding, ...]]
    doctor: Callable[[str | None, PurePath], tuple[Check, ...]]
    audit: Callable[[str, timedelta, tuple[str, ...], int], AuditReport]


def utc_now() -> datetime:
    return datetime.now(UTC)


def build_services(
    store: ProfileStore,
    minter: Callable[[], TokenMinter],
    secrets: Callable[[], SecretStore],
    sbx: Callable[[], SbxHost],
    audit_log: Callable[[], AuditLog],
    *,
    helper: PurePath,
    config_dir: PurePath,
) -> Services:
    return Services(
        add_profile=lambda name, sa, boundaries: service.add_profile(name, sa, boundaries, store=store),
        list_profiles=lambda: service.list_profiles(store=store),
        token=lambda name, target: service.token(name, target, store=store, minter=minter()),
        bind=lambda name, workspace, refresh, sandbox: service.bind(
            name,
            helper=helper,
            config_dir=config_dir,
            workspace=workspace,
            refresh=refresh,
            sandbox=sandbox,
            store=store,
            minter=minter(),
            secrets=secrets(),
        ),
        doctor=lambda name, workspace: service.doctor(
            name,
            helper=helper,
            config_dir=config_dir,
            workspace=workspace,
            store=store,
            minter=minter(),
            sbx=sbx(),
        ),
        audit=lambda name, window, projects, limit: service.audit(
            name, window, projects, limit, store=store, log=audit_log(), clock=utc_now
        ),
    )


def host_services(settings: Settings, helper: PurePath) -> Services:
    from gsk.adapters.json_profiles import JsonProfileStore

    @cache
    def minter() -> TokenMinter:
        from gsk.adapters.google_tokens import GoogleTokenMinter  # google-auth imported on first use only

        return GoogleTokenMinter()

    @cache
    def secrets() -> SecretStore:
        from gsk.adapters.sbx_cli import SbxCliSecretStore

        return SbxCliSecretStore(settings.sbx_command)

    @cache
    def sbx() -> SbxHost:
        from gsk.adapters.sbx_cli import SbxCliHost

        return SbxCliHost(settings.sbx_command)

    @cache
    def audit_log() -> AuditLog:
        from gsk.adapters.google_audit import GoogleAuditLog  # google-auth imported on first use only

        return GoogleAuditLog()

    return build_services(
        JsonProfileStore(settings.profiles_file),
        minter,
        secrets,
        sbx,
        audit_log,
        helper=helper,
        config_dir=settings.config_dir.resolve(),
    )
