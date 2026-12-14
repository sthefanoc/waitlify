"""Database-level identity constraints.

These bypass ``User.save()`` (and its canonicalization) with ``QuerySet.update`` and
``bulk_create`` so that only PostgreSQL stands between bad data and the table.
"""

import pytest
from django.db import IntegrityError, transaction

from modules.accounts.models import User


@pytest.fixture
def stored(db) -> User:
    return User.objects.create_user(email="stored@example.com")


@pytest.mark.parametrize(
    ("value", "constraint"),
    [
        ("Stored@Example.com", "accounts_user_email_lowercase"),
        (" stored@example.com", "accounts_user_email_lowercase"),
        ("stored@example.com ", "accounts_user_email_lowercase"),
        ("", "accounts_user_email_not_blank"),
    ],
)
def test_update_with_non_canonical_email_is_rejected(
    stored: User, value: str, constraint: str
) -> None:
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        User.objects.filter(pk=stored.pk).update(email=value)

    stored.refresh_from_db()
    assert stored.email == "stored@example.com"


@pytest.mark.parametrize("value", ["Upper@Example.com", " padded@example.com", ""])
def test_bulk_insert_with_non_canonical_email_is_rejected(db, value: str) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.bulk_create([User(email=value)])

    assert not User.objects.exists()


def test_duplicate_email_is_rejected(stored: User) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.bulk_create([User(email="stored@example.com")])

    assert User.objects.count() == 1


def test_canonical_email_is_accepted(stored: User) -> None:
    User.objects.filter(pk=stored.pk).update(email="renamed@example.com")

    stored.refresh_from_db()
    assert stored.email == "renamed@example.com"
