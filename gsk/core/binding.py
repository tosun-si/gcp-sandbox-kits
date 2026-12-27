"""How a profile is bound to the sbx secrets the gcp-auth kit declares."""

import shlex
from dataclasses import dataclass
from pathlib import PurePath

from gsk.core.errors import UnsafeHelperPathError
from gsk.core.profile import Profile, Target

# The credential services declared by the gcp-auth kit.
SECRET_SERVICES: dict[Target, str] = {Target.DEFAULT: "gcp", Target.STORAGE: "gcp-storage"}


@dataclass(frozen=True, slots=True)
class SecretBinding:
    """One `sbx secret set <service> --command <command> --refresh <refresh>`."""

    service: str
    command: str
    refresh: str
    sandbox: str | None


def plan_bindings(
    profile: Profile,
    *,
    helper: PurePath,
    config_dir: PurePath,
    workspace: PurePath,
    refresh: str,
    sandbox: str | None,
) -> tuple[SecretBinding, ...]:
    """The secrets to store so that sbx runs `gsk token` on the host, one per target.

    sbx runs the command on the host, outside the sandbox: the helper must be an absolute path that no sandbox can
    write, so not inside the workspace a sandbox mounts. sbx runs it without the caller's environment, so the command
    names the profile directory explicitly.
    """
    if not helper.is_absolute():
        raise UnsafeHelperPathError(f"the gsk path {helper} is not absolute; install gsk with `uv tool install`")
    if helper.is_relative_to(workspace):
        raise UnsafeHelperPathError(
            f"the gsk path {helper} is inside the workspace {workspace}, which a sandbox can write; "
            "install gsk outside of it with `uv tool install`"
        )
    if config_dir.is_relative_to(workspace):
        raise UnsafeHelperPathError(
            f"the profile directory {config_dir} is inside the workspace {workspace}: a sandbox could rewrite a "
            "profile to act as another service account; keep it outside (default ~/.config/gsk)"
        )
    return tuple(
        SecretBinding(
            service=service,
            command=shlex.join(
                [str(helper), "--config-dir", str(config_dir), "token", profile.name, "--target", target.value]
            ),
            refresh=refresh,
            sandbox=sandbox,
        )
        for target, service in SECRET_SERVICES.items()
    )
