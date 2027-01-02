"""Tokens minted with google-auth: impersonation from the host ADC, then Credential Access Boundaries for GCS."""

import json
import re
from typing import Any

from google.auth import default, downscoped, impersonated_credentials
from google.auth.exceptions import DefaultCredentialsError, RefreshError
from google.auth.transport.requests import Request

from gsk.core.errors import CredentialsError
from gsk.core.profile import Profile, boundary_condition

_SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]
_LIFETIME_S = 3600
_REAUTH = "the host credentials need a new sign-in: run `gcloud auth application-default login`"


_TROUBLESHOOTER = re.compile(r"\s*Remediate access with this Troubleshooter URL.*$", re.DOTALL)


def google_error_message(exc: Exception) -> str:
    """The message of the Google error in a RefreshError, one line, without the JSON around it."""
    for arg in exc.args:
        try:
            error = json.loads(arg)["error"] if isinstance(arg, str) else None
        except (ValueError, KeyError, TypeError):
            continue
        if isinstance(error, dict) and error.get("message"):
            return _TROUBLESHOOTER.sub("", str(error["message"])).strip()
    return " ".join(str(arg) for arg in exc.args)


class GoogleTokenMinter:
    def _impersonated(self, service_account: str) -> Any:
        try:
            source, _ = default(scopes=_SCOPES)
        except DefaultCredentialsError as exc:
            raise CredentialsError(
                "no Application Default Credentials on the host: run `gcloud auth application-default login`"
            ) from exc
        return impersonated_credentials.Credentials(
            source_credentials=source, target_principal=service_account, target_scopes=_SCOPES, lifetime=_LIFETIME_S
        )

    @staticmethod
    def _refresh(credentials: Any, service_account: str) -> str:
        try:
            credentials.refresh(Request())
        except RefreshError as exc:
            if "reauth" in str(exc).lower():
                raise CredentialsError(_REAUTH) from exc
            raise CredentialsError(
                f"cannot mint a token for {service_account}: {google_error_message(exc)}. The host account needs "
                "roles/iam.serviceAccountTokenCreator on it; a new grant can take a few minutes to apply"
            ) from exc
        return str(credentials.token)

    def check_host_credentials(self) -> None:
        try:
            source, _ = default(scopes=_SCOPES)
        except DefaultCredentialsError as exc:
            raise CredentialsError(
                "no Application Default Credentials on the host: run `gcloud auth application-default login`"
            ) from exc
        try:
            source.refresh(Request())  # an expired sign-in only shows on refresh
        except RefreshError as exc:
            raise CredentialsError(_REAUTH) from exc

    def service_account_token(self, service_account: str) -> str:
        return self._refresh(self._impersonated(service_account), service_account)

    def storage_token(self, profile: Profile) -> str:
        rules = [
            downscoped.AccessBoundaryRule(
                available_resource=f"//storage.googleapis.com/projects/_/buckets/{b.bucket}",
                available_permissions=[f"inRole:{b.role}"],
                availability_condition=(
                    downscoped.AvailabilityCondition(expression=condition)
                    if (condition := boundary_condition(b))
                    else None
                ),
            )
            for b in profile.gcs_boundaries
        ]
        credentials = downscoped.Credentials(
            source_credentials=self._impersonated(profile.service_account),
            credential_access_boundary=downscoped.CredentialAccessBoundary(rules=rules),
        )
        return self._refresh(credentials, profile.service_account)
