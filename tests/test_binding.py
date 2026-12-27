from pathlib import PurePath

import pytest

from gsk.core.binding import plan_bindings
from gsk.core.errors import UnsafeHelperPathError
from gsk.core.profile import Profile
from tests.conftest import SA

PROFILE = Profile("dev", SA)


def test_given_helper_outside_workspace_when_plan_bindings_then_one_command_secret_per_target() -> None:
    # WHEN
    bindings = plan_bindings(
        PROFILE,
        helper=PurePath("/home/me/.local/bin/gsk"),
        config_dir=PurePath("/home/me/.config/gsk"),
        workspace=PurePath("/home/me/repo"),
        refresh="45m",
        sandbox=None,
    )

    # THEN
    assert [(b.service, b.command, b.refresh) for b in bindings] == [
        ("gcp", "/home/me/.local/bin/gsk --config-dir /home/me/.config/gsk token dev --target default", "45m"),
        ("gcp-storage", "/home/me/.local/bin/gsk --config-dir /home/me/.config/gsk token dev --target storage", "45m"),
    ]


@pytest.mark.parametrize(
    "helper",
    [
        # --- Case 1: a relative path, resolved against a directory sbx does not use ---
        "gsk",
        # --- Case 2: the venv of the workspace, writable by a sandbox mounting it ---
        "/home/me/repo/.venv/bin/gsk",
    ],
)
def test_given_unsafe_helper_path_when_plan_bindings_then_error(helper: str) -> None:
    # WHEN / THEN
    with pytest.raises(UnsafeHelperPathError):
        plan_bindings(
            PROFILE,
            helper=PurePath(helper),
            config_dir=PurePath("/home/me/.config/gsk"),
            workspace=PurePath("/home/me/repo"),
            refresh="45m",
            sandbox=None,
        )


def test_given_profile_directory_in_workspace_when_plan_bindings_then_error() -> None:
    """A sandbox writing the profiles could switch a profile to a more privileged service account."""
    # WHEN / THEN
    with pytest.raises(UnsafeHelperPathError):
        plan_bindings(
            PROFILE,
            helper=PurePath("/home/me/.local/bin/gsk"),
            config_dir=PurePath("/home/me/repo/.gsk"),
            workspace=PurePath("/home/me/repo"),
            refresh="45m",
            sandbox=None,
        )
