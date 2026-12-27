from pathlib import PurePath

import pytest

from gsk import service
from gsk.core.errors import CredentialsError, ProfileNotFoundError
from gsk.core.profile import GcsBoundary, Profile, Target
from tests.conftest import SA, FakeProfileStore, FakeSecretStore, FakeTokenMinter

PLAIN = Profile("plain", SA)
BOUNDED = Profile("bounded", SA, (GcsBoundary("my-bucket", "allowed/", "roles/storage.objectViewer"),))


@pytest.mark.parametrize(
    ("profile", "target", "expected"),
    [
        # --- Case 1: the default target gets the service account token ---
        (BOUNDED, Target.DEFAULT, f"sa-token:{SA}"),
        # --- Case 2: storage with boundaries gets a downscoped token ---
        (BOUNDED, Target.STORAGE, "storage-token:bounded"),
        # --- Case 3: storage without boundaries falls back to the service account token ---
        (PLAIN, Target.STORAGE, f"sa-token:{SA}"),
    ],
)
def test_given_profile_and_target_when_token_then_matching_token(
    profile: Profile, target: Target, expected: str
) -> None:
    # WHEN
    token = service.token(profile.name, target, store=FakeProfileStore(profile), minter=FakeTokenMinter())

    # THEN
    assert token == expected


def test_given_unknown_profile_when_token_then_error() -> None:
    # WHEN / THEN
    with pytest.raises(ProfileNotFoundError):
        service.token("missing", Target.DEFAULT, store=FakeProfileStore(), minter=FakeTokenMinter())


def test_given_profile_when_add_profile_then_saved() -> None:
    # GIVEN
    store = FakeProfileStore()

    # WHEN
    service.add_profile("dev", SA, ("gs://my-bucket/allowed/:roles/storage.objectViewer",), store=store)

    # THEN
    assert store.get("dev") == Profile("dev", SA, (GcsBoundary("my-bucket", "allowed/", "roles/storage.objectViewer"),))


def test_given_mintable_profile_when_bind_then_both_secrets_stored() -> None:
    # GIVEN
    secrets = FakeSecretStore()

    # WHEN
    service.bind(
        "bounded",
        helper=PurePath("/opt/gsk"),
        config_dir=PurePath("/home/me/.config/gsk"),
        workspace=PurePath("/work"),
        refresh="45m",
        sandbox="my-sandbox",
        store=FakeProfileStore(BOUNDED),
        minter=FakeTokenMinter(),
        secrets=secrets,
    )

    # THEN
    assert [(b.service, b.sandbox) for b in secrets.bindings] == [("gcp", "my-sandbox"), ("gcp-storage", "my-sandbox")]


def test_given_service_account_not_impersonable_when_bind_then_error_and_nothing_stored() -> None:
    # GIVEN
    secrets = FakeSecretStore()

    # WHEN
    with pytest.raises(CredentialsError):
        service.bind(
            "plain",
            helper=PurePath("/opt/gsk"),
            config_dir=PurePath("/home/me/.config/gsk"),
            workspace=PurePath("/work"),
            refresh="45m",
            sandbox=None,
            store=FakeProfileStore(PLAIN),
            minter=FakeTokenMinter(denied=frozenset({SA})),
            secrets=secrets,
        )

    # THEN
    assert secrets.bindings == []
