import pytest

from gsk.core.errors import InvalidBoundaryError, InvalidProfileError
from gsk.core.profile import GcsBoundary, boundary_condition, new_profile, parse_gcs_boundary
from tests.conftest import SA


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # --- Case 1: a prefix ---
        (
            "gs://my-bucket/allowed/:roles/storage.objectViewer",
            GcsBoundary("my-bucket", "allowed/", "roles/storage.objectViewer"),
        ),
        # --- Case 2: the whole bucket ---
        ("gs://my-bucket:roles/storage.objectAdmin", GcsBoundary("my-bucket", "", "roles/storage.objectAdmin")),
        # --- Case 3: a nested prefix ---
        (
            "gs://my.bucket/a/b/:roles/storage.objectViewer",
            GcsBoundary("my.bucket", "a/b/", "roles/storage.objectViewer"),
        ),
    ],
)
def test_given_valid_boundary_when_parse_then_bucket_prefix_and_role(text: str, expected: GcsBoundary) -> None:
    # WHEN
    boundary = parse_gcs_boundary(text)

    # THEN
    assert boundary == expected


@pytest.mark.parametrize(
    "text",
    [
        # --- Case 1: no role ---
        "gs://my-bucket/allowed/",
        # --- Case 2: not a storage role ---
        "gs://my-bucket:roles/bigquery.dataViewer",
        # --- Case 3: not a gs:// URL ---
        "my-bucket:roles/storage.objectViewer",
    ],
)
def test_given_invalid_boundary_when_parse_then_error(text: str) -> None:
    # WHEN / THEN
    with pytest.raises(InvalidBoundaryError):
        parse_gcs_boundary(text)


@pytest.mark.parametrize(
    ("name", "service_account"),
    [
        # --- Case 1: uppercase profile name ---
        ("BigQuery", SA),
        # --- Case 2: a user, not a service account ---
        ("dev", "someone@example.com"),
    ],
)
def test_given_invalid_name_or_service_account_when_new_profile_then_error(name: str, service_account: str) -> None:
    # WHEN / THEN
    with pytest.raises(InvalidProfileError):
        new_profile(name, service_account)


@pytest.mark.parametrize(
    ("boundary", "expected"),
    [
        # --- Case 1: a prefix gives a startsWith condition on the objects ---
        (
            GcsBoundary("b", "allowed/", "roles/storage.objectViewer"),
            "resource.name.startsWith('projects/_/buckets/b/objects/allowed/') || "
            "api.getAttribute('storage.googleapis.com/objectListPrefix', '').startsWith('allowed/')",
        ),
        # --- Case 2: the whole bucket needs no condition ---
        (GcsBoundary("b", "", "roles/storage.objectViewer"), None),
    ],
)
def test_given_boundary_when_boundary_condition_then_cel_expression(
    boundary: GcsBoundary, expected: str | None
) -> None:
    # WHEN
    condition = boundary_condition(boundary)

    # THEN
    assert condition == expected
