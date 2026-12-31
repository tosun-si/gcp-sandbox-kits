"""What a service account did on Google Cloud, read from the Cloud Audit Logs."""

import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from gsk.core.errors import InvalidProfileError, InvalidWindowError

_WINDOW = re.compile(r"^(?P<amount>[1-9][0-9]*)(?P<unit>[mhd])$")
_UNITS = {"m": "minutes", "h": "hours", "d": "days"}
_SA_PROJECT = re.compile(r"@(?P<project>[a-z0-9-]+)\.iam\.gserviceaccount\.com$")
# google.rpc.Code: what the agent was refused.
_DENIED = {7: "denied", 16: "unauthenticated"}
# Cloud Audit Logs keep Data Access logs 30 days in the _Default bucket.
MAX_WINDOW = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class AuditEvent:
    timestamp: datetime
    project: str
    service: str
    method: str
    resource: str
    status_code: int
    status_message: str
    count: int = 1

    @property
    def outcome(self) -> str:
        if self.status_code == 0:
            return "ok"
        return _DENIED.get(self.status_code, f"error {self.status_code}")


@dataclass(frozen=True, slots=True)
class AuditReport:
    service_account: str
    projects: tuple[str, ...]
    since: datetime
    until: datetime
    events: tuple[AuditEvent, ...]
    truncated: bool

    @property
    def calls(self) -> int:
        return sum(event.count for event in self.events)

    @property
    def refused(self) -> int:
        return sum(event.count for event in self.events if event.status_code in _DENIED)


def collapse(events: list[AuditEvent]) -> tuple[AuditEvent, ...]:
    """Oldest first; the same call logged more than once in the same second is shown once, with its count."""
    grouped: dict[tuple[object, ...], AuditEvent] = {}
    for event in sorted(events, key=lambda e: e.timestamp):
        key = (event.timestamp.replace(microsecond=0), event.project, event.method, event.resource, event.status_code)
        first = grouped.get(key)
        grouped[key] = replace(first, count=first.count + 1) if first else event
    return tuple(grouped.values())


def parse_window(window: str) -> timedelta:
    """`30m`, `2h` or `7d`, up to the 30 days the Data Access logs are kept."""
    match = _WINDOW.match(window)
    if match is None:
        raise InvalidWindowError(f"invalid window {window!r}: use minutes, hours or days, e.g. 30m, 2h, 7d")
    delta = timedelta(**{_UNITS[match["unit"]]: int(match["amount"])})
    if delta > MAX_WINDOW:
        raise InvalidWindowError(f"window {window!r} is over 30 days, longer than the Data Access logs are kept")
    return delta


def service_account_project(service_account: str) -> str:
    """The project a user-managed service account belongs to, from its email."""
    match = _SA_PROJECT.search(service_account)
    if match is None:
        raise InvalidProfileError(f"cannot tell the project of {service_account}: pass --project")
    return match["project"]


def audit_filter(service_account: str, since: datetime, until: datetime) -> str:
    """The Logging query of the audit entries made by the service account, impersonated or downscoped."""
    return " AND ".join(
        [
            'logName:"/logs/cloudaudit.googleapis.com%2F"',
            f'protoPayload.authenticationInfo.principalEmail="{service_account}"',
            # BigQuery logs every call twice: also in the legacy AuditData format, under these method names.
            'NOT protoPayload.methodName=~"^(jobservice|tableservice|datasetservice|tabledataservice)\\."',
            f'timestamp>="{_rfc3339(since)}"',
            f'timestamp<"{_rfc3339(until)}"',
        ]
    )


def _rfc3339(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")
