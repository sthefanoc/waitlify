"""Move user identity from ``username`` to a canonical lowercase ``email``.

Step 1 of 2 (data). Every existing row gets a canonical email taken from ``email`` or,
when that is blank, from ``username``. The migration aborts without changing anything
if a row has no usable address or if two rows collapse to the same canonical address;
those rows must be resolved by an operator first. Error messages list user UUIDs only,
never addresses.

``username`` is made nullable first so that the reverse path of 0003 can re-add the
column before usernames are restored from emails.
"""

import django.contrib.auth.validators
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import migrations, models


def _canonical(value):
    return (value or "").strip().lower()


def populate_canonical_emails(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    manager = User._default_manager.db_manager(schema_editor.connection.alias)

    users = list(manager.only("pk", "email", "username").order_by("pk"))
    owners = {}
    invalid = []
    duplicates = set()

    for user in users:
        candidate = _canonical(user.email) or _canonical(user.username)
        try:
            validate_email(candidate)
        except ValidationError:
            invalid.append(str(user.pk))
            continue
        if candidate in owners:
            duplicates.update({str(owners[candidate]), str(user.pk)})
            continue
        owners[candidate] = user.pk
        user.email = candidate

    if invalid or duplicates:
        raise RuntimeError(
            "Cannot convert users to email identity. "
            f"Users without a usable email address: {sorted(invalid)}. "
            f"Users whose canonical email address collides: {sorted(duplicates)}. "
            "Resolve these rows manually and run the migration again."
        )

    for user in users:
        user.save(update_fields=["email"])


def restore_usernames(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    manager = User._default_manager.db_manager(schema_editor.connection.alias)
    max_length = User._meta.get_field("username").max_length

    too_long = [str(pk) for pk, email in manager.values_list("pk", "email") if len(email) > max_length]
    if too_long:
        raise RuntimeError(
            f"Cannot restore usernames: email longer than {max_length} characters for users "
            f"{sorted(too_long)}."
        )
    for user in manager.only("pk", "email"):
        user.username = user.email
        user.save(update_fields=["username"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="username",
            field=models.CharField(
                blank=True,
                null=True,
                error_messages={"unique": "A user with that username already exists."},
                help_text="Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.",
                max_length=150,
                unique=True,
                validators=[django.contrib.auth.validators.UnicodeUsernameValidator()],
                verbose_name="username",
            ),
        ),
        migrations.RunPython(populate_canonical_emails, restore_usernames),
    ]
