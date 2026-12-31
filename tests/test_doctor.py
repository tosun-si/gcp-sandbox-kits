from pathlib import PurePath

import pytest

from gsk import service
from gsk.core.doctor import (
    Check,
    Status,
    check_kit_sources,
    check_paths,
    check_sbx_version,
    check_secrets,
)
from gsk.core.profile import GcsBoundary, Profile
from tests.conftest import SA, FakeProfileStore, FakeSbxHost, FakeTokenMinter

HELPER = PurePath("/home/me/.local/share/uv/tools/gcp-sandbox-kits/bin/gsk")
CONFIG = PurePath("/home/me/.config/gsk")
WORKSPACE = PurePath("/home/me/project")


@pytest.mark.parametrize(
    ("version", "status"),
    [
        # --- Case 1: the tested version ---
        ("sbx version v0.57.0 9d19048", Status.OK),
        # --- Case 2: a newer version ---
        ("sbx version v0.60.1 abc", Status.OK),
        # --- Case 3: an older version is a warning, not a failure ---
        ("sbx version v0.50.2 abc", Status.WARN),
        # --- Case 4: unreadable output ---
        ("sbx version dev", Status.WARN),
        # --- Case 5: sbx not installed ---
        (None, Status.FAIL),
    ],
)
def test_given_sbx_version_when_check_then_status(version: str | None, status: Status) -> None:
    # WHEN / THEN
    assert check_sbx_version(version).status is status


@pytest.mark.parametrize(
    ("sources", "status"),
    [
        # --- Case 1: the sbx default allows all of Docker Hub ---
        (("docker.io/", "dhi.io/"), Status.OK),
        # --- Case 2: the exact namespace ---
        (("docker.io/groupbees/",), Status.OK),
        # --- Case 3: any source ---
        (("*",), Status.OK),
        # --- Case 4: another namespace only ---
        (("docker.io/someone/", "ghcr.io/"), Status.FAIL),
    ],
)
def test_given_allowed_sources_when_check_then_status(sources: tuple[str, ...], status: Status) -> None:
    # WHEN / THEN
    assert check_kit_sources(sources).status is status


def test_given_storage_secret_missing_when_check_secrets_then_fail_names_it() -> None:
    # WHEN
    check = check_secrets(frozenset({"gcp", "github"}))

    # THEN
    assert (check.status, "gcp-storage" in check.detail) == (Status.FAIL, True)


@pytest.mark.parametrize(
    ("helper", "config_dir", "status"),
    [
        # --- Case 1: installed with uv tool, profiles in ~/.config ---
        (HELPER, CONFIG, Status.OK),
        # --- Case 2: gsk run from the project venv, which a sandbox can write ---
        (WORKSPACE / ".venv/bin/gsk", CONFIG, Status.FAIL),
        # --- Case 3: profiles inside the workspace ---
        (HELPER, WORKSPACE / ".gsk", Status.FAIL),
    ],
)
def test_given_paths_when_check_then_status(helper: PurePath, config_dir: PurePath, status: Status) -> None:
    # WHEN / THEN
    assert check_paths(helper, config_dir, WORKSPACE).status is status


def _doctor(
    name: str | None = None,
    *,
    store: FakeProfileStore | None = None,
    minter: FakeTokenMinter | None = None,
    sbx: FakeSbxHost | None = None,
) -> dict[str, Check]:
    checks = service.doctor(
        name,
        helper=HELPER,
        config_dir=CONFIG,
        workspace=WORKSPACE,
        store=store or FakeProfileStore(Profile("dev", SA)),
        minter=minter or FakeTokenMinter(),
        sbx=sbx or FakeSbxHost(),
    )
    return {check.name: check for check in checks}


def test_given_healthy_host_when_doctor_then_every_check_ok() -> None:
    # WHEN
    checks = _doctor()

    # THEN
    assert {check.status for check in checks.values()} == {Status.OK}


def test_given_bounded_profile_when_doctor_then_storage_token_checked() -> None:
    # GIVEN
    bounded = Profile("data", SA, (GcsBoundary("my-bucket", "p/", "roles/storage.objectViewer"),))

    # WHEN
    checks = _doctor(store=FakeProfileStore(bounded))

    # THEN
    assert "downscoped" in checks["profile data"].detail


def test_given_token_creator_missing_when_doctor_then_profile_fails() -> None:
    # WHEN
    checks = _doctor(minter=FakeTokenMinter(denied=frozenset({SA})))

    # THEN
    assert checks["profile dev"].status is Status.FAIL


def test_given_no_adc_when_doctor_then_profiles_not_checked() -> None:
    # WHEN
    checks = _doctor(minter=FakeTokenMinter(adc=False))

    # THEN
    assert (checks["host credentials"].status, "profile dev" in checks) == (Status.FAIL, False)


def test_given_sbx_missing_when_doctor_then_sbx_checks_skipped_and_credentials_still_checked() -> None:
    # WHEN
    checks = _doctor(sbx=FakeSbxHost(version=None))

    # THEN
    assert (checks["sbx"].status, "sbx secrets" in checks, checks["profile dev"].status) == (
        Status.FAIL,
        False,
        Status.OK,
    )


def test_given_unknown_profile_when_doctor_then_profiles_fail() -> None:
    # WHEN
    checks = _doctor("missing")

    # THEN
    assert checks["profiles"].status is Status.FAIL
