"""In-memory fakes of the ports, matching the Protocols structurally."""

from gsk.core.audit import AuditEvent
from gsk.core.binding import SecretBinding
from gsk.core.errors import AuditUnavailableError, CredentialsError, ProfileNotFoundError
from gsk.core.profile import Profile

SA = "gsk-test@my-project.iam.gserviceaccount.com"


class FakeProfileStore:
    def __init__(self, *profiles: Profile) -> None:
        self.profiles = {p.name: p for p in profiles}

    def get(self, name: str) -> Profile:
        if name not in self.profiles:
            raise ProfileNotFoundError(f"no profile {name!r}")
        return self.profiles[name]

    def list(self) -> tuple[Profile, ...]:
        return tuple(sorted(self.profiles.values(), key=lambda p: p.name))

    def save(self, profile: Profile) -> None:
        self.profiles[profile.name] = profile


class FakeTokenMinter:
    def __init__(self, denied: frozenset[str] = frozenset(), *, adc: bool = True) -> None:
        self._denied = denied
        self._adc = adc

    def check_host_credentials(self) -> None:
        if not self._adc:
            raise CredentialsError("no Application Default Credentials on the host")

    def service_account_token(self, service_account: str) -> str:
        if service_account in self._denied:
            raise CredentialsError(f"cannot mint a token for {service_account}")
        return f"sa-token:{service_account}"

    def storage_token(self, profile: Profile) -> str:
        self.service_account_token(profile.service_account)
        return f"storage-token:{profile.name}"


class FakeSecretStore:
    def __init__(self) -> None:
        self.bindings: list[SecretBinding] = []

    def set_command_secret(self, binding: SecretBinding) -> None:
        self.bindings.append(binding)


class FakeSbxHost:
    def __init__(
        self,
        version: str | None = "sbx version v0.57.0 abc",
        sources: tuple[str, ...] = ("docker.io/", "dhi.io/"),
        secrets: frozenset[str] = frozenset({"gcp", "gcp-storage"}),
    ) -> None:
        self._version, self._sources, self._secrets = version, sources, secrets

    def version(self) -> str | None:
        return self._version

    def kit_sources(self) -> tuple[str, ...]:
        return self._sources

    def secret_names(self) -> frozenset[str]:
        return self._secrets


class FakeAuditLog:
    def __init__(
        self, events: dict[str, tuple[AuditEvent, ...]] | None = None, unreadable: frozenset[str] = frozenset()
    ) -> None:
        self._events = events or {}
        self._unreadable = unreadable
        self.queries: list[str] = []

    def events(self, project: str, query: str, limit: int) -> tuple[tuple[AuditEvent, ...], bool]:
        if project in self._unreadable:
            raise AuditUnavailableError(f"cannot read the audit logs of {project}")
        self.queries.append(query)
        found = self._events.get(project, ())
        return found[:limit], len(found) > limit
