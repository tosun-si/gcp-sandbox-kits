import json
from pathlib import PurePath

import pytest
from typer.testing import CliRunner

from gsk import cli
from gsk.core.errors import InvalidWindowError, ProfileNotFoundError
from gsk.core.profile import Profile
from gsk.wiring import Services, build_services
from tests.conftest import SA, FakeAuditLog, FakeProfileStore, FakeSbxHost, FakeSecretStore, FakeTokenMinter

runner = CliRunner()


def fake_services(*profiles: Profile) -> Services:
    return build_services(
        FakeProfileStore(*profiles),
        FakeTokenMinter,
        FakeSecretStore,
        FakeSbxHost,
        FakeAuditLog,
        helper=PurePath("/opt/gsk"),
        config_dir=PurePath("/home/me/.config/gsk"),
    )


def test_given_profile_when_token_then_token_alone_on_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services(Profile("dev", SA)))

    # WHEN
    result = runner.invoke(cli.app, ["token", "dev"])

    # THEN
    assert (result.exit_code, result.stdout) == (0, f"sa-token:{SA}\n")


def test_given_invalid_target_when_token_then_usage_error(monkeypatch: pytest.MonkeyPatch) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services(Profile("dev", SA)))

    # WHEN
    result = runner.invoke(cli.app, ["token", "dev", "--target", "bigquery"])

    # THEN
    assert result.exit_code == 2


def test_given_new_profile_when_profile_add_then_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    # GIVEN
    services = fake_services()
    monkeypatch.setattr(cli, "services", lambda: services)

    # WHEN
    runner.invoke(
        cli.app, ["profile", "add", "dev", "--sa", SA, "--gcs-boundary", "gs://my-bucket/p/:roles/storage.objectViewer"]
    )
    result = runner.invoke(cli.app, ["profile", "list"])

    # THEN
    assert result.stdout == f"dev\t{SA}\tgs://my-bucket/p/:roles/storage.objectViewer\n"


@pytest.mark.parametrize(
    ("profiles", "exit_code"),
    [
        # --- Case 1: a profile whose token can be minted: healthy ---
        ((Profile("dev", SA),), 0),
        # --- Case 2: no profile at all: a failing check ---
        ((), 1),
    ],
)
def test_given_host_setup_when_doctor_then_exit_code_follows_failures(
    monkeypatch: pytest.MonkeyPatch, profiles: tuple[Profile, ...], exit_code: int
) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services(*profiles))

    # WHEN
    result = runner.invoke(cli.app, ["doctor"])

    # THEN
    assert result.exit_code == exit_code


def test_given_profile_when_audit_json_then_report_on_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services(Profile("dev", SA)))

    # WHEN
    result = runner.invoke(cli.app, ["audit", "dev", "--since", "2h", "--format", "json"])

    # THEN
    assert (result.exit_code, json.loads(result.stdout)["projects"]) == (0, ["my-project"])


@pytest.mark.parametrize(
    ("args", "error"),
    [
        # --- Case 1: a window gsk cannot read, raised for run() to map to exit code 1 ---
        (["audit", "dev", "--since", "2 hours"], InvalidWindowError),
        # --- Case 2: an unknown profile ---
        (["audit", "missing"], ProfileNotFoundError),
    ],
)
def test_given_bad_audit_input_when_audit_then_domain_error(
    monkeypatch: pytest.MonkeyPatch, args: list[str], error: type[Exception]
) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services(Profile("dev", SA)))

    # WHEN
    result = runner.invoke(cli.app, args)

    # THEN
    assert isinstance(result.exception, error)


@pytest.mark.parametrize(
    "command",
    [
        # --- Case 1: the app itself ---
        [],
        # --- Case 2: the profile group and its commands ---
        ["profile"],
        ["profile", "add"],
        ["profile", "list"],
        # --- Case 3: the other commands ---
        ["token"],
        ["bind"],
        ["doctor"],
        ["audit"],
    ],
)
def test_given_any_command_when_help_then_rendered_without_error(command: list[str]) -> None:
    # WHEN
    result = runner.invoke(cli.app, [*command, "--help"])

    # THEN
    assert (result.exit_code, result.exception) == (0, None)
