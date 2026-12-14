"""Legacy data through 0002 (canonicalize) and 0003 (email identity).

Each test rewinds ``accounts`` to ``0001_initial``, inserts rows through the historical
model (which still has ``username`` and a blank-able, non-unique ``email``), then runs
the forward migrations. Teardown always restores the latest schema.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from modules.accounts.models import User

LEGACY = [("accounts", "0001_initial")]
CANONICALIZE = ("accounts", "0002_canonicalize_user_emails")
IDENTITY = [("accounts", "0003_email_identity")]

pytestmark = pytest.mark.django_db(transaction=True)


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    return MigrationExecutor(connection).loader.project_state(targets).apps


def _applied() -> set:
    return set(MigrationExecutor(connection).loader.applied_migrations)


@pytest.fixture
def legacy_user_model():
    apps = _migrate(LEGACY)
    model = apps.get_model("accounts", "User")
    yield model
    if IDENTITY[0] not in _applied():
        # A failed forward migration leaves the legacy schema and its rows in place.
        model.objects.all().delete()
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


def test_forward_migration_canonicalizes_emails_and_keeps_primary_keys(legacy_user_model):
    mixed = legacy_user_model.objects.create(
        username="mixed", email="  Mixed.Case@Example.COM ", password="!"
    )
    from_username = legacy_user_model.objects.create(
        username=" Bob@Example.org ", email="", password="!"
    )
    whitespace_email = legacy_user_model.objects.create(
        username="Carol@Example.net", email="   ", password="!"
    )

    _migrate(IDENTITY)

    assert User.objects.get(pk=mixed.pk).email == "mixed.case@example.com"
    assert User.objects.get(pk=from_username.pk).email == "bob@example.org"
    assert User.objects.get(pk=whitespace_email.pk).email == "carol@example.net"
    assert User.objects.count() == 3


def test_forward_migration_on_empty_table_succeeds(legacy_user_model):
    _migrate(IDENTITY)

    assert IDENTITY[0] in _applied()


@pytest.mark.parametrize(
    ("email", "username"),
    [
        ("", "not-an-email"),
        ("   ", ""),
        ("not-an-email", "also-not-an-email"),
    ],
)
def test_forward_migration_aborts_on_unusable_address(legacy_user_model, email, username):
    good = legacy_user_model.objects.create(username="good", email="good@example.com")
    bad = legacy_user_model.objects.create(username=username, email=email)

    with pytest.raises(RuntimeError, match="without a usable email address") as excinfo:
        _migrate(IDENTITY)

    message = str(excinfo.value)
    assert str(bad.pk) in message
    assert str(good.pk) not in message
    assert "good@example.com" not in message
    # 0002 is atomic: nothing was recorded or rewritten.
    assert CANONICALIZE not in _applied()
    assert legacy_user_model.objects.get(pk=bad.pk).email == email
    assert legacy_user_model.objects.get(pk=good.pk).username == "good"


def test_forward_migration_aborts_on_canonical_duplicates(legacy_user_model):
    first = legacy_user_model.objects.create(username="first", email="Dup@Example.com")
    second = legacy_user_model.objects.create(username="second", email=" dup@example.com")
    via_username = legacy_user_model.objects.create(username="DUP@example.com", email="")
    unrelated = legacy_user_model.objects.create(username="solo", email="solo@example.com")

    with pytest.raises(RuntimeError, match="collides") as excinfo:
        _migrate(IDENTITY)

    message = str(excinfo.value)
    for row in (first, second, via_username):
        assert str(row.pk) in message
    assert str(unrelated.pk) not in message
    assert "dup@example.com" not in message.lower()
    assert CANONICALIZE not in _applied()
    assert legacy_user_model.objects.get(pk=first.pk).email == "Dup@Example.com"


def test_forward_migration_succeeds_after_operator_resolves_duplicates(legacy_user_model):
    keep = legacy_user_model.objects.create(username="keep", email="Dup@Example.com")
    drop = legacy_user_model.objects.create(username="drop", email="dup@example.com")

    with pytest.raises(RuntimeError, match="collides"):
        _migrate(IDENTITY)

    legacy_user_model.objects.filter(pk=drop.pk).update(email="renamed@example.com")
    _migrate(IDENTITY)

    assert User.objects.get(pk=keep.pk).email == "dup@example.com"
    assert User.objects.get(pk=drop.pk).email == "renamed@example.com"


def test_schema_after_migration_enforces_canonical_email(legacy_user_model):
    _migrate(IDENTITY)

    table = User._meta.db_table
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(cursor, table)
        constraints = connection.introspection.get_constraints(cursor, table)
    columns = {column.name for column in description}

    assert "username" not in columns
    assert "accounts_user_email_lowercase" in constraints
    assert "accounts_user_email_not_blank" in constraints
    assert any(info["unique"] and info["columns"] == ["email"] for info in constraints.values())
