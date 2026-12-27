"""Errors a user can act on. Every message says what to fix."""


class GskError(Exception):
    """Base class of the errors of gsk."""


class InvalidBoundaryError(GskError):
    """A GCS boundary is not `gs://<bucket>[/<prefix>]:<role>`."""


class InvalidProfileError(GskError):
    """A profile name or service account email is not valid."""


class ProfileNotFoundError(GskError):
    """No profile with this name in the profile store."""


class CredentialsError(GskError):
    """The host credentials cannot mint a token for the service account."""


class UnsafeHelperPathError(GskError):
    """The helper path that sbx would run is relative or inside a workspace a sandbox could write."""


class SbxError(GskError):
    """The sbx CLI is missing or refused a command."""
