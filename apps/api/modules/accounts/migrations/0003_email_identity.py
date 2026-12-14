"""Make canonical email the user identifier.

Step 2 of 2 (schema). Runs in its own transaction after 0002 has canonicalized every
row. Drops ``username``, makes ``email`` unique and non-blank, and adds a check
constraint so the database rejects any address that is not already lowercase and
trimmed of leading and trailing spaces.
"""

import django.db.models.functions.text
import modules.accounts.managers
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_canonicalize_user_emails"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="user",
            name="username",
        ),
        migrations.AlterField(
            model_name="user",
            name="email",
            field=models.EmailField(
                error_messages={"unique": "A user with that email address already exists."},
                max_length=254,
                unique=True,
                verbose_name="email address",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    email=django.db.models.functions.text.Lower(
                        django.db.models.functions.text.Trim("email")
                    )
                ),
                name="accounts_user_email_lowercase",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=models.Q(("email", ""), _negated=True),
                name="accounts_user_email_not_blank",
            ),
        ),
        migrations.AlterModelManagers(
            name="user",
            managers=[
                ("objects", modules.accounts.managers.UserManager()),
            ],
        ),
    ]
