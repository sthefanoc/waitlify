from django.contrib.auth.base_user import BaseUserManager


def canonicalize_email(value: str | None) -> str:
    """Return the canonical form of an email address: trimmed and fully lowercased.

    The whole address is lowercased (not only the domain) so that one mailbox maps to
    exactly one account. The database enforces the same rule with a check constraint.
    """
    return (value or "").strip().lower()


class UserManager(BaseUserManager):
    """Manager for the email-identified user model."""

    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        return canonicalize_email(email)

    def get_by_natural_key(self, username: str):
        # Authentication looks users up by natural key; canonicalize so that login is
        # case-insensitive while storage stays canonical.
        return self.get(**{self.model.USERNAME_FIELD: canonicalize_email(username)})

    def _create_user(self, email: str, password: str | None, **extra_fields):
        email = self.normalize_email(email)
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(email, password, **extra_fields)
