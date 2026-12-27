"""The sbx secret store, through the sbx CLI."""

import shutil
import subprocess

from gsk.core.binding import SecretBinding
from gsk.core.errors import SbxError


class SbxCliSecretStore:
    def __init__(self, sbx: str = "sbx") -> None:
        self._sbx = sbx

    def set_command_secret(self, binding: SecretBinding) -> None:
        sbx = shutil.which(self._sbx)
        if sbx is None:
            raise SbxError("the sbx CLI is not installed: see https://docs.docker.com/ai/sandboxes/")
        args = [sbx, "secret", "set", binding.service, "--command", binding.command, "--refresh", binding.refresh]
        args += ["--sandbox", binding.sandbox] if binding.sandbox else []
        result = subprocess.run([*args, "--no-input"], capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise SbxError(f"`sbx secret set {binding.service}` failed: {(result.stderr or result.stdout).strip()}")
