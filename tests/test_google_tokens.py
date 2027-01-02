import json

import pytest
from google.auth.exceptions import RefreshError

from gsk.adapters.google_tokens import google_error_message

_DENIED = json.dumps(
    {
        "error": {
            "code": 403,
            "message": "Permission 'iam.serviceAccounts.getAccessToken' denied on resource (or it may not exist). "
            "Remediate access with this Troubleshooter URL or share it with your administrator - "
            "https://console.cloud.google.com/iam-admin/troubleshooter/summary;errorId=abc .",
            "status": "PERMISSION_DENIED",
        }
    },
    indent=2,
)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        # --- Case 1: the JSON body of an impersonation refused by IAM, troubleshooter link dropped ---
        (
            RefreshError("Unable to acquire impersonated credentials", _DENIED),
            "Permission 'iam.serviceAccounts.getAccessToken' denied on resource (or it may not exist).",
        ),
        # --- Case 2: no JSON body, the arguments as they are ---
        (
            RefreshError("Unable to acquire impersonated credentials", "timeout"),
            "Unable to acquire impersonated credentials timeout",
        ),
    ],
)
def test_given_refresh_error_when_google_error_message_then_one_line_message(
    error: RefreshError, expected: str
) -> None:
    # WHEN
    message = google_error_message(error)

    # THEN
    assert message == expected
