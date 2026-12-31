"""The checks of `gsk doctor`: pure rules over what the host reports."""

import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath

from gsk.core.binding import SECRET_SERVICES

# The sbx version gsk is tested with (command secrets refreshed by sbx, Kit spec v3).
TESTED_SBX = (0, 57, 0)
# Where the kits are published; sbx only runs kits from an allowed source.
KIT_SOURCE = "docker.io/groupbees/"

_VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")


class Status(StrEnum):
    OK = "ok"
    WARN = "warn"
    FAIL = "fail"


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    status: Status
    detail: str


def check_sbx_version(version: str | None) -> Check:
    if version is None:
        return Check("sbx", Status.FAIL, "the sbx CLI is not installed: see https://docs.docker.com/ai/sandboxes/")
    match = _VERSION.search(version)
    if match is None:
        return Check("sbx", Status.WARN, f"cannot read the sbx version from {version!r}")
    found = tuple(int(part) for part in match.groups())
    tested = ".".join(map(str, TESTED_SBX))
    if found < TESTED_SBX:
        return Check("sbx", Status.WARN, f"sbx {match.group(0)} is older than {tested}, the version gsk is tested with")
    return Check("sbx", Status.OK, match.group(0))


def check_kit_sources(sources: tuple[str, ...]) -> Check:
    if any(source == "*" or KIT_SOURCE.startswith(source) for source in sources):
        return Check("kit sources", Status.OK, f"{KIT_SOURCE} is allowed")
    return Check(
        "kit sources",
        Status.FAIL,
        f"sbx refuses the kits of {KIT_SOURCE}: add it to kit.allowedSources with `sbx settings set`",
    )


def check_secrets(names: frozenset[str]) -> Check:
    missing = sorted(set(SECRET_SERVICES.values()) - names)
    if missing:
        return Check("sbx secrets", Status.FAIL, f"missing {', '.join(missing)}: run `gsk bind <profile>`")
    # sbx shows neither the value nor the command of a secret: `gsk bind` again to be sure they run this gsk.
    stored = " and ".join(sorted(SECRET_SERVICES.values()))
    return Check("sbx secrets", Status.OK, f"{stored} are stored (rerun `gsk bind <profile>` after moving gsk)")


def check_paths(helper: PurePath, config_dir: PurePath, workspace: PurePath) -> Check:
    """The paths sbx runs from must stay out of the workspace a sandbox can write (see plan_bindings)."""
    if not helper.is_absolute():
        return Check("gsk path", Status.FAIL, f"{helper} is not absolute: install gsk with `uv tool install`")
    if helper.is_relative_to(workspace):
        return Check(
            "gsk path",
            Status.FAIL,
            f"{helper} is inside {workspace}, which a sandbox can write: use the gsk of `uv tool install`",
        )
    if config_dir.is_relative_to(workspace):
        return Check(
            "gsk path",
            Status.FAIL,
            f"the profile directory {config_dir} is inside {workspace}, which a sandbox can write",
        )
    return Check("gsk path", Status.OK, str(helper))


def healthy(checks: tuple[Check, ...]) -> bool:
    return all(check.status is not Status.FAIL for check in checks)
