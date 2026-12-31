"""The Cloud Audit Logs, read with the host credentials through the Logging API (entries.list)."""

import re
from datetime import datetime
from typing import Any

from google.auth import default
from google.auth.exceptions import DefaultCredentialsError, RefreshError
from google.auth.transport.requests import AuthorizedSession

from gsk.core.audit import AuditEvent
from gsk.core.errors import AuditUnavailableError, CredentialsError

_ENTRIES = "https://logging.googleapis.com/v2/entries:list"
_SCOPES = ["https://www.googleapis.com/auth/logging.read"]
_PAGE = 100
# Logging returns nanoseconds; datetime keeps microseconds.
_FRACTION = re.compile(r"\.(\d{6})\d*")


class GoogleAuditLog:
    def __init__(self) -> None:
        try:
            credentials, _ = default(scopes=_SCOPES)
        except DefaultCredentialsError as exc:
            raise CredentialsError(
                "no Application Default Credentials on the host: run `gcloud auth application-default login`"
            ) from exc
        self._session = AuthorizedSession(credentials)

    def events(self, project: str, query: str, limit: int) -> tuple[tuple[AuditEvent, ...], bool]:
        events: list[AuditEvent] = []
        body: dict[str, Any] = {
            "resourceNames": [f"projects/{project}"],
            "filter": query,
            "orderBy": "timestamp desc",
        }
        while True:
            body["pageSize"] = min(_PAGE, limit - len(events))
            try:
                response = self._session.post(_ENTRIES, json=body, timeout=60)
            except RefreshError as exc:
                raise CredentialsError(
                    "the host credentials cannot get a token: run `gcloud auth application-default login`"
                ) from exc
            if response.status_code == 403:
                raise AuditUnavailableError(
                    f"cannot read the audit logs of {project}: the host account needs "
                    "roles/logging.privateLogViewer there (Data Access logs are private)"
                )
            if not response.ok:
                raise AuditUnavailableError(f"cannot read the audit logs of {project}: {response.text.strip()}")
            page = response.json()
            events += [_event(project, entry) for entry in page.get("entries", [])]
            token = page.get("nextPageToken")
            if not token or len(events) >= limit:
                return tuple(events), bool(token)
            body["pageToken"] = token


def _event(project: str, entry: dict[str, Any]) -> AuditEvent:
    payload = entry.get("protoPayload", {})
    status = payload.get("status", {})
    return AuditEvent(
        timestamp=datetime.fromisoformat(_FRACTION.sub(r".\1", entry["timestamp"]).replace("Z", "+00:00")),
        project=project,
        service=payload.get("serviceName", ""),
        method=payload.get("methodName", ""),
        resource=payload.get("resourceName", ""),
        status_code=int(status.get("code", 0)),
        status_message=status.get("message", ""),
    )
