"""The operations of gsk: one function each, ports as keyword-only arguments."""

from pathlib import PurePath

from gsk.core.binding import SecretBinding, plan_bindings
from gsk.core.profile import Profile, Target, new_profile
from gsk.ports import ProfileStore, SecretStore, TokenMinter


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
