from importlib import import_module

import pytest
from django.conf import settings
from django.contrib.sessions.models import Session

from modules.accounts import services
from modules.accounts.models import User
from modules.accounts.serializers import INVALID_CREDENTIALS, UserUpdateSerializer
from modules.accounts.views import REGISTER_ACCEPTED

from .support import (
    LOGIN_URL,
    LOGOUT_URL,
    ME_URL,
    NEW_PASSWORD,
    OTHER_PASSWORD,
    PASSWORD,
    REGISTER_URL,
    Browser,
)

pytestmark = pytest.mark.django_db


# Registration ---------------------------------------------------------------------------


def test_register_creates_account_without_signing_in(browser: Browser, mailoutbox) -> None:
    response = browser.post(
        REGISTER_URL,
        {"email": " New.Person@Example.com ", "password": PASSWORD, "first_name": "New"},
    )

    assert response.status_code == 202
    assert response.json() == {"detail": REGISTER_ACCEPTED}
    created = User.objects.get(email="new.person@example.com")
    assert created.first_name == "New"
    assert created.check_password(PASSWORD)
    assert browser.session_key is None
    assert browser.get(ME_URL).status_code == 403
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ["new.person@example.com"]
    assert PASSWORD not in mailoutbox[0].body


def test_register_existing_email_answers_identically(browser: Browser, user, mailoutbox) -> None:
    response = browser.post(REGISTER_URL, {"email": "OWNER@example.com", "password": PASSWORD})

    assert response.status_code == 202
    assert response.json() == {"detail": REGISTER_ACCEPTED}
    assert User.objects.filter(email="owner@example.com").count() == 1
    user.refresh_from_db()
    assert user.first_name == "Olive"
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == [user.email]
    assert "already exists" in mailoutbox[0].body


def test_register_ignores_privilege_fields(browser: Browser) -> None:
    response = browser.post(
        REGISTER_URL,
        {
            "email": "climber@example.com",
            "password": PASSWORD,
            "is_staff": True,
            "is_superuser": True,
            "is_active": False,
            "id": "00000000-0000-0000-0000-000000000001",
        },
    )

    assert response.status_code == 202
    created = User.objects.get(email="climber@example.com")
    assert not created.is_staff
    assert not created.is_superuser
    assert created.is_active
    assert str(created.pk) != "00000000-0000-0000-0000-000000000001"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"email": "weak@example.com", "password": "password"}, "password"),
        ({"email": "weak@example.com", "password": "weak@example.com"}, "password"),
        ({"email": "not-an-email", "password": PASSWORD}, "email"),
        ({"password": PASSWORD}, "email"),
    ],
)
def test_register_validation_errors(browser: Browser, payload: dict, field: str) -> None:
    response = browser.post(REGISTER_URL, payload)

    assert response.status_code == 400
    assert field in response.json()
    assert not User.objects.exists()


# Login and logout -----------------------------------------------------------------------


def test_login_starts_session_and_returns_user(browser: Browser, user) -> None:
    response = browser.login("  Owner@Example.COM ", PASSWORD)

    assert response.status_code == 200
    assert response.json() == {
        "id": str(user.pk),
        "email": "owner@example.com",
        "first_name": "Olive",
        "last_name": "Owner",
    }
    assert browser.session_key is not None
    assert Session.objects.filter(session_key=browser.session_key).exists()
    assert browser.get(ME_URL).json()["id"] == str(user.pk)


def test_login_rotates_session_key(browser: Browser, user) -> None:
    # Seed an anonymous session first. Django keeps the key when the same user signs in
    # again, so rotation is only observable when moving from anonymous to authenticated.
    anonymous = import_module(settings.SESSION_ENGINE).SessionStore()
    anonymous["seed"] = "anonymous"
    anonymous.create()
    first = anonymous.session_key
    browser.client.cookies[settings.SESSION_COOKIE_NAME] = first
    assert browser.session_key == first
    assert Session.objects.filter(session_key=first).exists()

    response = browser.login(user.email, PASSWORD)

    assert response.status_code == 200
    assert browser.session_key is not None
    assert browser.session_key != first
    assert not Session.objects.filter(session_key=first).exists()
    assert browser.get(ME_URL).json()["id"] == str(user.pk)


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("owner@example.com", "wrong-password"),
        ("nobody@example.com", PASSWORD),
        ("inactive@example.com", PASSWORD),
    ],
)
def test_login_failures_share_one_message(browser: Browser, user, email, password) -> None:
    User.objects.create_user(email="inactive@example.com", password=PASSWORD, is_active=False)

    response = browser.login(email, password)

    assert response.status_code == 400
    assert response.json() == {"non_field_errors": [INVALID_CREDENTIALS]}
    assert browser.session_key is None


def test_logout_ends_session(signed_in: Browser) -> None:
    key = signed_in.session_key

    response = signed_in.post(LOGOUT_URL)

    assert response.status_code == 204
    assert signed_in.get(ME_URL).status_code == 403
    assert not Session.objects.filter(session_key=key).exists()


def test_logout_is_idempotent_for_anonymous(browser: Browser) -> None:
    assert browser.post(LOGOUT_URL).status_code == 204


def test_me_requires_authentication(browser: Browser) -> None:
    assert browser.get(ME_URL).status_code == 403
    assert browser.patch(ME_URL, {"first_name": "Anon"}).status_code == 403


def test_me_is_never_cached(signed_in: Browser) -> None:
    assert "no-store" in signed_in.get(ME_URL)["Cache-Control"]


def test_me_rejects_unsupported_methods(signed_in: Browser) -> None:
    assert signed_in.post(ME_URL, {}).status_code == 405
    response = signed_in.client.put(
        ME_URL, {"first_name": "X"}, format="json", HTTP_X_CSRFTOKEN=signed_in.csrf_token
    )
    assert response.status_code == 405


def test_session_is_bound_to_inactive_state(signed_in: Browser, user) -> None:
    User.objects.filter(pk=user.pk).update(is_active=False)

    assert signed_in.get(ME_URL).status_code == 403


# Profile update and escalation ---------------------------------------------------------


def test_profile_update_changes_only_names(signed_in: Browser, user) -> None:
    response = signed_in.patch(ME_URL, {"first_name": "Opal", "last_name": "Owens"})

    assert response.status_code == 200
    assert response.json()["first_name"] == "Opal"
    user.refresh_from_db()
    assert (user.first_name, user.last_name) == ("Opal", "Owens")
    assert user.email == "owner@example.com"


@pytest.mark.parametrize(
    "payload",
    [
        {"is_staff": True},
        {"is_superuser": True},
        {"is_active": False},
        {"email": "takeover@example.com"},
        {"password": "plain-text-password"},
        {"id": "00000000-0000-0000-0000-000000000001"},
        {"groups": [1]},
        {"user_permissions": [1]},
        {"date_joined": "2000-01-01T00:00:00Z"},
        {"first_name": "Ok", "is_superuser": True},
    ],
)
def test_profile_update_rejects_privileged_or_identity_fields(
    signed_in: Browser, user, payload: dict
) -> None:
    response = signed_in.patch(ME_URL, payload)

    assert response.status_code == 400
    errors = response.json()
    for key in set(payload) - {"first_name", "last_name"}:
        assert errors[key] == ["This field cannot be updated."]
    user.refresh_from_db()
    assert user.first_name == "Olive"
    assert user.email == "owner@example.com"
    assert not user.is_staff
    assert not user.is_superuser
    assert user.is_active
    assert user.check_password(PASSWORD)


def test_profile_update_touches_only_the_signed_in_account(
    signed_in: Browser, user, other_user
) -> None:
    signed_in.patch(ME_URL, {"first_name": "Changed"})

    other_user.refresh_from_db()
    assert other_user.first_name == "Otto"
    assert signed_in.get(ME_URL).json()["id"] == str(user.pk)


def test_profile_update_does_not_overwrite_concurrent_password_change(user) -> None:
    # ``stale`` plays the role of request.user loaded before another request changed
    # the password; its in-memory hash is outdated.
    stale = User.objects.get(pk=user.pk)
    services.set_user_password(User.objects.get(pk=user.pk), NEW_PASSWORD)

    serializer = UserUpdateSerializer(stale, data={"first_name": "Late"}, partial=True)
    assert serializer.is_valid(), serializer.errors
    serializer.save()

    user.refresh_from_db()
    assert user.first_name == "Late"
    assert user.check_password(NEW_PASSWORD)
    assert not user.check_password(PASSWORD)


def test_update_profile_service_rejects_other_fields(user) -> None:
    with pytest.raises(ValueError, match="Not profile fields"):
        services.update_profile(user, email="x@example.com")


def test_empty_profile_update_is_a_no_op(signed_in: Browser, user) -> None:
    response = signed_in.patch(ME_URL, {})

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.first_name == "Olive"


def test_sessions_are_independent_per_account(user, other_user) -> None:
    owner = Browser()
    other = Browser()
    owner.login(user.email, PASSWORD)
    other.login(other_user.email, OTHER_PASSWORD)

    assert owner.get(ME_URL).json()["email"] == user.email
    assert other.get(ME_URL).json()["email"] == other_user.email
    assert owner.session_key != other.session_key


def test_login_url_is_public(browser: Browser) -> None:
    # Explicit public exception: an anonymous caller reaches validation, not a 403.
    assert browser.post(LOGIN_URL, {}).status_code == 400
