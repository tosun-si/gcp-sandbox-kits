from pathlib import PurePath

import pytest
from typer.testing import CliRunner

from gsk import cli
from gsk.core.profile import Profile
from gsk.wiring import Services, build_services
from tests.conftest import SA, FakeProfileStore, FakeSecretStore, FakeTokenMinter

runner = CliRunner()


def fake_services(*profiles: Profile) -> Services:
    return build_services(
        FakeProfileStore(*profiles),
        FakeTokenMinter,
        FakeSecretStore,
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
