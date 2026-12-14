import uuid
from typing import ClassVar

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower, Trim
from django.utils.translation import gettext_lazy as _

from .managers import UserManager, canonicalize_email


class User(AbstractUser):
    """Project user model identified by a canonical, unique, lowercase email address.

    The primary key is a non-sequential UUID. ``username`` is removed; ``email`` is the
    login identifier. Canonical form (trimmed, lowercase, non-blank) and uniqueness are
    enforced by the database, not only by application code.
    """

    username = None
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(
        _("email address"),
        unique=True,
        error_messages={"unique": _("A user with that email address already exists.")},
    )

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects = UserManager()

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        constraints = (
            # Canonical means lowercase with no leading or trailing spaces. SQL TRIM only
            # strips spaces; canonicalize_email() strips all whitespace before saving.
            models.CheckConstraint(
                condition=models.Q(email=Lower(Trim("email"))),
                name="accounts_user_email_lowercase",
            ),
            models.CheckConstraint(
                condition=~models.Q(email=""),
                name="accounts_user_email_not_blank",
            ),
        )

    def __str__(self) -> str:
        return self.get_username()

    def save(self, *args, **kwargs) -> None:
        self.email = canonicalize_email(self.email)
        super().save(*args, **kwargs)
