"""Account business rules, kept independent of the HTTP transport.

Functions here never log email addresses, passwords or tokens. Delivery failures are
logged with the user's UUID and the exception class only.
"""

import logging

from django.conf import settings
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .managers import canonicalize_email
from .models import User

logger = logging.getLogger(__name__)


def _deliver(*, subject: str, body: str, recipient: str, user_id) -> None:
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [recipient], fail_silently=False)
    except Exception as exc:
        # Delivery failures must not change the API response or reveal account state.
        logger.error(
            "account email delivery failed user_id=%s error=%s", user_id, type(exc).__name__
        )


def _frontend_url(path: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/{path.lstrip('/')}"


def register_user(*, email: str, password: str, first_name: str = "", last_name: str = "") -> None:
    """Create an account, or notify the existing owner, without revealing which happened.

    The password is always hashed (inside ``create_user``) so both branches cost about
    the same. A concurrent registration for the same address is handled by the database
    unique constraint and treated as an existing account.
    """
    email = canonicalize_email(email)
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email=email, password=password, first_name=first_name, last_name=last_name
            )
    except IntegrityError:
        existing = User.objects.filter(email=email, is_active=True).first()
        if existing is not None:
            _deliver(
                subject="Waitlify sign-up attempt",
                body=(
                    "Someone tried to create a Waitlify account with this email address, "
                    "but an account already exists.\n\n"
                    "If this was you, sign in instead. If you forgot your password, use "
                    f"the password reset option at {_frontend_url('/login')}.\n\n"
                    "If this was not you, you can ignore this message."
                ),
                recipient=existing.email,
                user_id=existing.pk,
            )
        return

    _deliver(
        subject="Welcome to Waitlify",
        body=(f"Your Waitlify account has been created.\n\nSign in at {_frontend_url('/login')}."),
        recipient=user.email,
        user_id=user.pk,
    )


def build_password_reset_link(user: User) -> str:
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return _frontend_url(f"/reset-password/{uid}/{token}")


def request_password_reset(*, email: str) -> None:
    """Email a reset link to the matching active account with a usable password, if any.

    Uses Django's ``PasswordResetForm.get_users`` eligibility rules and the default
    token generator. The link points at the trusted ``FRONTEND_URL`` setting, never at
    the request Host header.
    """
    email = canonicalize_email(email)
    hours = max(1, settings.PASSWORD_RESET_TIMEOUT // 3600)
    for user in PasswordResetForm().get_users(email):
        _deliver(
            subject="Reset your Waitlify password",
            body=(
                "We received a request to reset the password for your Waitlify account.\n\n"
                f"Open this link to choose a new password:\n{build_password_reset_link(user)}\n\n"
                f"The link expires in {hours} hour(s) and can be used once.\n\n"
                "If you did not request this, you can ignore this message."
            ),
            recipient=user.email,
            user_id=user.pk,
        )


class InvalidPasswordResetLink(Exception):
    """The reset link is malformed, expired, already used, or for an inactive account."""


def reset_password(*, uidb64: str, token: str, new_password: str) -> None:
    """Set a new password from a reset link, consuming the link exactly once.

    The user row is locked with ``SELECT ... FOR UPDATE`` before the token is checked
    and stays locked until the new hash is committed. A concurrent request with the same
    link waits for the lock, then reads the new password hash, which invalidates the
    token, so the link cannot be replayed in a race.

    Raises ``InvalidPasswordResetLink`` for any unusable link, and Django's
    ``ValidationError`` when the new password fails the configured validators.
    """
    with transaction.atomic():
        try:
            pk = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.select_for_update().get(pk=pk, is_active=True)
        except (
            TypeError,
            ValueError,
            OverflowError,
            DjangoValidationError,
            User.DoesNotExist,
        ) as exc:
            raise InvalidPasswordResetLink from exc
        if not default_token_generator.check_token(user, token):
            raise InvalidPasswordResetLink
        validate_password(new_password, user=user)
        set_user_password(user, new_password)


def set_user_password(user: User, new_password: str) -> None:
    """Persist a new password. Changing the hash invalidates outstanding reset tokens
    and every session created with the previous password."""
    user.set_password(new_password)
    user.save(update_fields=["password"])


PROFILE_FIELDS = ("first_name", "last_name")


def update_profile(user: User, **changes: str) -> User:
    """Update profile fields only.

    Saves with ``update_fields`` so that a stale in-memory ``user`` (for example
    ``request.user`` loaded before a concurrent password change) never writes back an
    old password hash or any other column it did not change.
    """
    unknown = set(changes) - set(PROFILE_FIELDS)
    if unknown:
        raise ValueError(f"Not profile fields: {sorted(unknown)}")
    fields = [name for name in PROFILE_FIELDS if name in changes]
    for name in fields:
        setattr(user, name, changes[name])
    if fields:
        user.save(update_fields=fields)
    return user
