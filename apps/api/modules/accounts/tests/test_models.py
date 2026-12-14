import uuid

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model

from modules.accounts.models import User


def test_custom_user_model_is_active() -> None:
    assert settings.AUTH_USER_MODEL == "accounts.User"
    assert get_user_model() is User


@pytest.mark.django_db
def test_user_primary_key_is_uuid() -> None:
    user = User.objects.create_user(username="first-user", password="correct-horse-battery")

    assert isinstance(user.pk, uuid.UUID)
    assert user.check_password("correct-horse-battery")
    assert str(user) == "first-user"


@pytest.mark.django_db
def test_user_primary_keys_are_unique() -> None:
    first = User.objects.create_user(username="first-user")
    second = User.objects.create_user(username="second-user")

    assert first.pk != second.pk
