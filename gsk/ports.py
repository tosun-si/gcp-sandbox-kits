"""Outbound ports of gsk."""

from typing import Protocol

from gsk.core.audit import AuditEvent
from gsk.core.binding import SecretBinding
from gsk.core.profile import Profile


class ProfileStore(Protocol):
    """Where the profiles live on the host."""

    def get(self, name: str) -> Profile:
        """Raises ProfileNotFoundError when no profile has this name."""
        ...

    def list(self) -> tuple[Profile, ...]: ...

    def save(self, profile: Profile) -> None:
        """Creates or replaces the profile with the same name."""
        ...


class TokenMinter(Protocol):
    """Mints access tokens from the host credentials."""

    def service_account_token(self, service_account: str) -> str:
        """A token of the service account, by impersonation. Raises CredentialsError."""
        ...

    def storage_token(self, profile: Profile) -> str:
        """A token of the profile's service account, downscoped to its GCS boundaries. Raises CredentialsError."""
        ...

    def check_host_credentials(self) -> None:
        """Raises CredentialsError when the host has no Application Default Credentials."""
        ...


class SecretStore(Protocol):
    """The sbx secret store of the host."""

    def set_command_secret(self, binding: SecretBinding) -> None:
        """Stores a command secret that sbx runs and refreshes on the host. Raises SbxError."""
        ...


class SbxHost(Protocol):
    """What the sbx installation of the host reports."""

    def version(self) -> str | None:
        """The output of `sbx version`, or None when sbx is not installed."""
        ...

    def kit_sources(self) -> tuple[str, ...]:
        """The `kit.allowedSources` prefixes. Raises SbxError."""
        ...

    def secret_names(self) -> frozenset[str]:
        """The names of the stored secrets, never their values. Raises SbxError."""
        ...


class AuditLog(Protocol):
    """The Cloud Audit Logs of a project. Read-only."""

    def events(self, project: str, query: str, limit: int) -> tuple[tuple[AuditEvent, ...], bool]:
        """The newest `limit` entries matching the Logging query, and whether more were left out.

        Raises AuditUnavailableError when the project's logs cannot be read.
        """
        ...
