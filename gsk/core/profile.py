"""Profiles: which service account a sandbox acts as, and which GCS prefixes its storage token is limited to."""

import re
from dataclasses import dataclass
from enum import StrEnum

from gsk.core.errors import InvalidBoundaryError, InvalidProfileError

_BOUNDARY = re.compile(
    r"^gs://(?P<bucket>[a-z0-9][a-z0-9._-]{1,220}[a-z0-9])(?:/(?P<prefix>[^:]*))?:(?P<role>roles/storage\.[A-Za-z]+)$"
)
_PROFILE_NAME = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
_SERVICE_ACCOUNT = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]@[a-z0-9-]+\.iam\.gserviceaccount\.com$")


class Target(StrEnum):
    """The API a token is for. A token downscoped by Credential Access Boundaries is only accepted by Cloud Storage."""

    DEFAULT = "default"
    STORAGE = "storage"


@dataclass(frozen=True, slots=True)
class GcsBoundary:
    """Objects of `bucket` under `prefix` (all objects when empty), with the permissions of `role`."""

    bucket: str
    prefix: str
    role: str


@dataclass(frozen=True, slots=True)
class Profile:
    name: str
    service_account: str
    gcs_boundaries: tuple[GcsBoundary, ...] = ()


def parse_gcs_boundary(text: str) -> GcsBoundary:
    """Parse `gs://<bucket>[/<prefix>]:<role>`, e.g. `gs://my-bucket/allowed/:roles/storage.objectViewer`."""
    match = _BOUNDARY.match(text)
    if match is None:
        raise InvalidBoundaryError(
            f"invalid GCS boundary {text!r}: expected gs://<bucket>[/<prefix>]:roles/storage.<role>"
        )
    return GcsBoundary(bucket=match["bucket"], prefix=match["prefix"] or "", role=match["role"])


def new_profile(name: str, service_account: str, boundaries: tuple[str, ...] = ()) -> Profile:
    """Validate and build a profile."""
    if _PROFILE_NAME.match(name) is None:
        raise InvalidProfileError(f"invalid profile name {name!r}: lowercase letters, digits and dashes")
    if _SERVICE_ACCOUNT.match(service_account) is None:
        raise InvalidProfileError(
            f"invalid service account {service_account!r}: expected <name>@<project>.iam.gserviceaccount.com"
        )
    return Profile(name, service_account, tuple(parse_gcs_boundary(b) for b in boundaries))


def boundary_condition(boundary: GcsBoundary) -> str | None:
    """The CEL condition limiting a boundary to its prefix, or None for the whole bucket.

    Objects match on their name; listing the bucket matches on the listed prefix, which clients such as
    `gcloud storage cp` need before they write.
    """
    if not boundary.prefix:
        return None
    return (
        f"resource.name.startsWith('projects/_/buckets/{boundary.bucket}/objects/{boundary.prefix}') || "
        f"api.getAttribute('storage.googleapis.com/objectListPrefix', '').startsWith('{boundary.prefix}')"
    )
