"""Outbound ports of gsk."""

from typing import Protocol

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


class SecretStore(Protocol):
    """The sbx secret store of the host."""

    def set_command_secret(self, binding: SecretBinding) -> None:
        """Stores a command secret that sbx runs and refreshes on the host. Raises SbxError."""
        ...
