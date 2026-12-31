"""The sbx secret store, through the sbx CLI."""

import json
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


class SbxCliHost:
    def __init__(self, sbx: str = "sbx") -> None:
        self._sbx = sbx

    def _run(self, *args: str) -> str:
        sbx = shutil.which(self._sbx)
        if sbx is None:
            raise SbxError("the sbx CLI is not installed: see https://docs.docker.com/ai/sandboxes/")
        result = subprocess.run([sbx, *args, "--no-input"], capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise SbxError(f"`sbx {' '.join(args)}` failed: {(result.stderr or result.stdout).strip()}")
        return result.stdout

    def version(self) -> str | None:
        if shutil.which(self._sbx) is None:
            return None
        return self._run("version").strip()

    def kit_sources(self) -> tuple[str, ...]:
        setting = json.loads(self._run("settings", "get", "kit.allowedSources", "--json"))
        return tuple(str(source) for source in setting["value"])

    def secret_names(self) -> frozenset[str]:
        # The listing shows "(stored)" in place of a value; only the names are read.
        listing = json.loads(self._run("secret", "ls", "--json"))
        return frozenset(str(secret["name"]) for secret in listing["secrets"])
