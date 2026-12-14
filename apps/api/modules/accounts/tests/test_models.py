import uuid

import pytest
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model

from modules.accounts.managers import canonicalize_email
from modules.accounts.models import User

from .support import PASSWORD


def test_custom_user_model_is_active() -> None:
    assert settings.AUTH_USER_MODEL == "accounts.User"
    assert get_user_model() is User


def test_email_is_the_identifier_and_username_is_gone() -> None:
    assert User.USERNAME_FIELD == "email"
    assert User.EMAIL_FIELD == "email"
    assert list(User.REQUIRED_FIELDS) == []
    assert "username" not in {field.name for field in User._meta.get_fields()}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Someone@Example.COM", "someone@example.com"),
        ("  padded@example.com\t\n", "padded@example.com"),
        ("", ""),
        (None, ""),
    ],
)
def test_canonicalize_email(raw: str | None, expected: str) -> None:
    assert canonicalize_email(raw) == expected


@pytest.mark.django_db
def test_user_primary_key_is_uuid() -> None:
    user = User.objects.create_user(email="first@example.com", password=PASSWORD)

    assert isinstance(user.pk, uuid.UUID)
    assert user.check_password(PASSWORD)
    assert str(user) == "first@example.com"


@pytest.mark.django_db
def test_user_primary_keys_are_unique() -> None:
    first = User.objects.create_user(email="first@example.com")
    second = User.objects.create_user(email="second@example.com")

    assert first.pk != second.pk


@pytest.mark.django_db
def test_create_user_stores_canonical_email_and_defaults() -> None:
    user = User.objects.create_user(email="  New.Person@Example.COM ", password=PASSWORD)

    user.refresh_from_db()
    assert user.email == "new.person@example.com"
    assert user.is_active
    assert not user.is_staff
    assert not user.is_superuser


@pytest.mark.django_db
def test_create_user_without_password_has_unusable_password() -> None:
    user = User.objects.create_user(email="nopass@example.com")

    assert not user.has_usable_password()


@pytest.mark.django_db
@pytest.mark.parametrize("email", ["", "   ", None])
def test_create_user_requires_email(email: str | None) -> None:
    with pytest.raises(ValueError, match="email address is required"):
        User.objects.create_user(email=email, password=PASSWORD)


@pytest.mark.django_db
def test_create_superuser_sets_flags() -> None:
    admin = User.objects.create_superuser(email="Admin@Example.com", password=PASSWORD)

    assert admin.email == "admin@example.com"
    assert admin.is_staff
    assert admin.is_superuser


@pytest.mark.django_db
@pytest.mark.parametrize("flag", ["is_staff", "is_superuser"])
def test_create_superuser_rejects_false_flags(flag: str) -> None:
    with pytest.raises(ValueError, match=f"{flag}=True"):
        User.objects.create_superuser(email="admin@example.com", password=PASSWORD, **{flag: False})


@pytest.mark.django_db
def test_save_canonicalizes_email() -> None:
    user = User.objects.create_user(email="person@example.com")
    user.email = "  Changed@Example.com "
    user.save()

    user.refresh_from_db()
    assert user.email == "changed@example.com"


@pytest.mark.django_db
def test_natural_key_lookup_is_case_insensitive() -> None:
    user = User.objects.create_user(email="person@example.com")

    assert User.objects.get_by_natural_key("  PERSON@example.COM ") == user


@pytest.mark.django_db
def test_authenticate_accepts_any_case_of_email() -> None:
    user = User.objects.create_user(email="person@example.com", password=PASSWORD)

    assert authenticate(username="Person@Example.com", password=PASSWORD) == user
    assert authenticate(username="person@example.com", password="wrong-password") is None
