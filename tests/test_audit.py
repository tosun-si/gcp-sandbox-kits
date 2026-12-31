from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from gsk import service
from gsk.adapters.google_audit import _event
from gsk.core.audit import AuditEvent, audit_filter, parse_window, service_account_project
from gsk.core.errors import AuditUnavailableError, InvalidProfileError, InvalidWindowError
from gsk.core.profile import Profile
from tests.conftest import SA, FakeAuditLog, FakeProfileStore

NOW = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)


def _at(minute: int, code: int = 0, project: str = "my-project") -> AuditEvent:
    return AuditEvent(NOW - timedelta(minutes=minute), project, "bigquery.googleapis.com", "m", "r", code, "")


@pytest.mark.parametrize(
    ("window", "expected"),
    [
        # --- Case 1: minutes ---
        ("30m", timedelta(minutes=30)),
        # --- Case 2: hours ---
        ("2h", timedelta(hours=2)),
        # --- Case 3: days, up to the 30 days of the Data Access logs ---
        ("30d", timedelta(days=30)),
    ],
)
def test_given_window_when_parse_then_timedelta(window: str, expected: timedelta) -> None:
    # WHEN / THEN
    assert parse_window(window) == expected


@pytest.mark.parametrize(
    "window",
    [
        # --- Case 1: no unit ---
        "2",
        # --- Case 2: unknown unit ---
        "2w",
        # --- Case 3: zero ---
        "0h",
        # --- Case 4: longer than the logs are kept ---
        "31d",
    ],
)
def test_given_invalid_window_when_parse_then_error(window: str) -> None:
    # WHEN / THEN
    with pytest.raises(InvalidWindowError):
        parse_window(window)


def test_given_service_account_when_project_then_from_email() -> None:
    # WHEN / THEN
    assert service_account_project(SA) == "my-project"


def test_given_google_managed_account_when_project_then_error() -> None:
    # WHEN / THEN
    with pytest.raises(InvalidProfileError):
        service_account_project("123-compute@developer.gserviceaccount.com")


def test_given_window_when_audit_filter_then_principal_and_bounds() -> None:
    # WHEN
    query = audit_filter(SA, NOW - timedelta(hours=1), NOW)

    # THEN
    assert query == (
        'logName:"/logs/cloudaudit.googleapis.com%2F" AND '
        f'protoPayload.authenticationInfo.principalEmail="{SA}" AND '
        'NOT protoPayload.methodName=~"^(jobservice|tableservice|datasetservice|tabledataservice)\\." AND '
        'timestamp>="2026-12-31T11:00:00Z" AND timestamp<"2026-12-31T12:00:00Z"'
    )


@pytest.mark.parametrize(
    ("code", "outcome"),
    [
        # --- Case 1: success ---
        (0, "ok"),
        # --- Case 2: PERMISSION_DENIED, what IAM refused the agent ---
        (7, "denied"),
        # --- Case 3: any other error keeps its code ---
        (5, "error 5"),
    ],
)
def test_given_status_code_when_outcome_then_label(code: int, outcome: str) -> None:
    # WHEN / THEN
    assert _at(1, code).outcome == outcome


def test_given_events_of_two_projects_when_audit_then_merged_oldest_first() -> None:
    # GIVEN
    log = FakeAuditLog({"a": (_at(5, project="a"), _at(30, 7, project="a")), "b": (_at(10, project="b"),)})

    # WHEN
    report = service.audit(
        "dev", timedelta(hours=1), ("a", "b"), store=FakeProfileStore(Profile("dev", SA)), log=log, clock=lambda: NOW
    )

    # THEN
    assert ([e.project for e in report.events], report.refused, report.truncated) == (["a", "b", "a"], 1, False)


def test_given_no_project_when_audit_then_service_account_project_read() -> None:
    # WHEN
    report = service.audit(
        "dev", timedelta(hours=1), store=FakeProfileStore(Profile("dev", SA)), log=FakeAuditLog(), clock=lambda: NOW
    )

    # THEN
    assert (report.projects, report.since) == (("my-project",), NOW - timedelta(hours=1))


def test_given_more_events_than_limit_when_audit_then_truncated() -> None:
    # GIVEN
    log = FakeAuditLog({"my-project": (_at(1), _at(2), _at(3))})

    # WHEN
    report = service.audit(
        "dev", timedelta(hours=1), limit=2, store=FakeProfileStore(Profile("dev", SA)), log=log, clock=lambda: NOW
    )

    # THEN
    assert (len(report.events), report.truncated) == (2, True)


def test_given_unreadable_project_when_audit_then_error_not_empty_report() -> None:
    # WHEN / THEN
    with pytest.raises(AuditUnavailableError):
        service.audit(
            "dev",
            timedelta(hours=1),
            store=FakeProfileStore(Profile("dev", SA)),
            log=FakeAuditLog(unreadable=frozenset({"my-project"})),
            clock=lambda: NOW,
        )


def test_given_logging_entry_with_nanoseconds_when_parse_then_event() -> None:
    # GIVEN
    entry = {
        "timestamp": "2026-12-31T11:59:58.123456789Z",
        "protoPayload": {
            "serviceName": "bigquery.googleapis.com",
            "methodName": "google.cloud.bigquery.v2.DatasetService.DeleteDataset",
            "resourceName": "projects/my-project/datasets/ro",
            "status": {"code": 7, "message": "Access Denied"},
        },
    }

    # WHEN
    event = _event("my-project", entry)

    # THEN
    assert (event.timestamp, event.outcome) == (datetime(2026, 12, 31, 11, 59, 58, 123456, tzinfo=UTC), "denied")


def test_given_same_call_logged_twice_in_a_second_when_audit_then_shown_once_with_count() -> None:
    # GIVEN
    first = _at(1, 7)
    log = FakeAuditLog({"my-project": (first, replace(first, timestamp=first.timestamp + timedelta(milliseconds=3)))})

    # WHEN
    report = service.audit(
        "dev", timedelta(hours=1), store=FakeProfileStore(Profile("dev", SA)), log=log, clock=lambda: NOW
    )

    # THEN
    assert ([e.count for e in report.events], report.calls, report.refused) == ([2], 2, 2)
