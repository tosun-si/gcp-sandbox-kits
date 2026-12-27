"""Profiles in a JSON file of the host config directory."""

import json
import os
from dataclasses import asdict
from pathlib import Path

from gsk.core.errors import ProfileNotFoundError
from gsk.core.profile import GcsBoundary, Profile


class JsonProfileStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def _read(self) -> dict[str, Profile]:
        if not self._path.exists():
            return {}
        raw = json.loads(self._path.read_text())
        return {
            name: Profile(
                name=name,
                service_account=entry["service_account"],
                gcs_boundaries=tuple(GcsBoundary(**b) for b in entry.get("gcs_boundaries", [])),
            )
            for name, entry in raw.get("profiles", {}).items()
        }

    def get(self, name: str) -> Profile:
        profiles = self._read()
        if name not in profiles:
            raise ProfileNotFoundError(f"no profile {name!r} in {self._path}; create it with `gsk profile add`")
        return profiles[name]

    def list(self) -> tuple[Profile, ...]:
        return tuple(sorted(self._read().values(), key=lambda p: p.name))

    def save(self, profile: Profile) -> None:
        profiles = self._read() | {profile.name: profile}
        content = {
            "profiles": {
                p.name: {"service_account": p.service_account, "gcs_boundaries": [asdict(b) for b in p.gcs_boundaries]}
                for p in profiles.values()
            }
        }
        self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(content, indent=2) + "\n")
        os.chmod(tmp, 0o600)
        tmp.replace(self._path)
