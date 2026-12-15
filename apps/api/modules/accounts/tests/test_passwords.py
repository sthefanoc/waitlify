import threading

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import connections, transaction
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from modules.accounts import services
from modules.accounts.models import User
from modules.accounts.serializers import INVALID_RESET_LINK
from modules.accounts.views import RESET_ACCEPTED
from modules.notifications.tasks import drain

from .support import (
    ME_URL,
    NEW_PASSWORD,
    OTHER_PASSWORD,
    PASSWORD,
    PASSWORD_CHANGE_URL,
    PASSWORD_RESET_CONFIRM_URL,
    PASSWORD_RESET_URL,
    Browser,
    reset_link_parts,
)

INVALID_LINK_ERROR = {"non_field_errors": [INVALID_RESET_LINK]}


def _link(user: User) -> tuple[str, str]:
    return urlsafe_base64_encode(force_bytes(user.pk)), default_token_generator.make_token(user)


def _confirm(browser: Browser, uid: str, token: str, new_password: str = NEW_PASSWORD):
    return browser.post(
        PASSWORD_RESET_CONFIRM_URL, {"uid": uid, "token": token, "new_password": new_password}
    )


# Password change ------------------------------------------------------------------------


@pytest.mark.django_db
def test_change_password_keeps_current_session_and_ends_others(signed_in: Browser, user) -> None:
    elsewhere = Browser()
    elsewhere.login(user.email, PASSWORD)

    response = signed_in.post(
        PASSWORD_CHANGE_URL, {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 204
    assert signed_in.get(ME_URL).status_code == 200
    assert elsewhere.get(ME_URL).status_code == 403
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    assert Browser().login(user.email, PASSWORD).status_code == 400
    assert Browser().login(user.email, NEW_PASSWORD).status_code == 200


@pytest.mark.django_db
def test_change_password_requires_current_password(signed_in: Browser, user) -> None:
    response = signed_in.post(
        PASSWORD_CHANGE_URL, {"current_password": "wrong-password", "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 400
    assert "current_password" in response.json()
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


@pytest.mark.django_db
def test_change_password_rejects_another_accounts_password(
    signed_in: Browser, user, other_user
) -> None:
    response = signed_in.post(
        PASSWORD_CHANGE_URL, {"current_password": OTHER_PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 400
    user.refresh_from_db()
    other_user.refresh_from_db()
    assert user.check_password(PASSWORD)
    assert other_user.check_password(OTHER_PASSWORD)


@pytest.mark.django_db
def test_change_password_affects_only_signed_in_account(
    signed_in: Browser, user, other_user
) -> None:
    other = Browser()
    other.login(other_user.email, OTHER_PASSWORD)

    signed_in.post(
        PASSWORD_CHANGE_URL, {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    )

    other_user.refresh_from_db()
    assert other_user.check_password(OTHER_PASSWORD)
    assert other.get(ME_URL).status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("new_password", ["password", "12345678901", "owner@example.com", "short"])
def test_change_password_runs_validators(signed_in: Browser, user, new_password: str) -> None:
    response = signed_in.post(
        PASSWORD_CHANGE_URL, {"current_password": PASSWORD, "new_password": new_password}
    )

    assert response.status_code == 400
    assert "new_password" in response.json()
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


@pytest.mark.django_db
def test_change_password_requires_authentication(browser: Browser) -> None:
    response = browser.post(
        PASSWORD_CHANGE_URL, {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 403


# Password reset request -----------------------------------------------------------------


@pytest.mark.django_db
def test_reset_request_emails_link_to_frontend(browser: Browser, user, settings, mailoutbox):
    settings.FRONTEND_URL = "https://app.waitlify.test/"

    response = browser.post(PASSWORD_RESET_URL, {"email": " OWNER@example.com"})

    assert response.status_code == 202
    assert response.json() == {"detail": RESET_ACCEPTED}
    assert not mailoutbox
    drain()
    assert len(mailoutbox) == 1
    message = mailoutbox[0]
    assert message.to == [user.email]
    assert "https://app.waitlify.test/reset-password/" in message.body
    # Built from FRONTEND_URL, never from the request Host.
    assert "testserver" not in message.body
    uid, token = reset_link_parts(message)
    assert default_token_generator.check_token(user, token)
    assert uid == urlsafe_base64_encode(force_bytes(user.pk))


@pytest.mark.django_db
def test_reset_request_answers_alike_for_ineligible_accounts(browser: Browser, mailoutbox):
    User.objects.create_user(email="inactive@example.com", password=PASSWORD, is_active=False)
    User.objects.create_user(email="nopassword@example.com")
    bodies = []

    for email in ("nobody@example.com", "inactive@example.com", "nopassword@example.com"):
        response = browser.post(PASSWORD_RESET_URL, {"email": email})
        assert response.status_code == 202
        bodies.append(response.json())

    assert bodies == [{"detail": RESET_ACCEPTED}] * 3
    assert mailoutbox == []


# Password reset confirm -----------------------------------------------------------------


@pytest.mark.django_db
def test_reset_flow_sets_password_and_ends_sessions(user, mailoutbox) -> None:
    existing = Browser()
    existing.login(user.email, PASSWORD)
    anonymous = Browser()
    anonymous.post(PASSWORD_RESET_URL, {"email": user.email})
    drain()
    uid, token = reset_link_parts(mailoutbox[0])

    response = _confirm(anonymous, uid, token)

    assert response.status_code == 204
    assert anonymous.session_key is None
    assert anonymous.get(ME_URL).status_code == 403
    assert existing.get(ME_URL).status_code == 403
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    assert Browser().login(user.email, NEW_PASSWORD).status_code == 200


@pytest.mark.django_db
def test_reset_link_cannot_be_replayed(browser: Browser, user) -> None:
    uid, token = _link(user)
    assert _confirm(browser, uid, token).status_code == 204

    replay = _confirm(browser, uid, token, new_password="Second-Attempt-Pass-92")

    assert replay.status_code == 400
    assert replay.json() == INVALID_LINK_ERROR
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)


@pytest.mark.django_db
def test_reset_link_is_invalidated_by_later_password_change(browser: Browser, user) -> None:
    uid, token = _link(user)
    services.set_user_password(user, "Interim-Lighthouse-Pass-64")

    response = _confirm(browser, uid, token)

    assert response.status_code == 400
    assert response.json() == INVALID_LINK_ERROR


@pytest.mark.django_db
def test_reset_link_is_invalidated_by_login(browser: Browser, user) -> None:
    uid, token = _link(user)
    Browser().login(user.email, PASSWORD)

    assert _confirm(browser, uid, token).json() == INVALID_LINK_ERROR


@pytest.mark.django_db
def test_expired_reset_link_is_rejected(browser: Browser, user, settings) -> None:
    uid, token = _link(user)
    settings.PASSWORD_RESET_TIMEOUT = -1

    assert _confirm(browser, uid, token).json() == INVALID_LINK_ERROR


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("uid", "token"),
    [
        ("!!!", "token"),
        ("", "token"),
        (urlsafe_base64_encode(b"not-a-uuid"), "token"),
        (urlsafe_base64_encode(b"\xff\xfe"), "token"),
        (urlsafe_base64_encode(b"00000000-0000-0000-0000-000000000000"), "token"),
    ],
)
def test_malformed_reset_links_share_one_error(browser: Browser, user, uid: str, token: str):
    response = _confirm(browser, uid, token)

    assert response.status_code == 400
    if uid:
        assert response.json() == INVALID_LINK_ERROR
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


@pytest.mark.django_db
def test_reset_link_for_inactive_user_is_rejected(browser: Browser, user) -> None:
    uid, token = _link(user)
    User.objects.filter(pk=user.pk).update(is_active=False)

    assert _confirm(browser, uid, token).json() == INVALID_LINK_ERROR


@pytest.mark.django_db
def test_reset_tokens_do_not_cross_accounts(browser: Browser, user, other_user) -> None:
    user_uid, user_token = _link(user)
    other_uid, other_token = _link(other_user)

    for uid, token in ((user_uid, other_token), (other_uid, user_token)):
        response = _confirm(browser, uid, token)
        assert response.status_code == 400
        assert response.json() == INVALID_LINK_ERROR

    user.refresh_from_db()
    other_user.refresh_from_db()
    assert user.check_password(PASSWORD)
    assert other_user.check_password(OTHER_PASSWORD)


@pytest.mark.django_db
def test_reset_does_not_end_other_accounts_sessions(browser: Browser, user, other_user) -> None:
    other = Browser()
    other.login(other_user.email, OTHER_PASSWORD)
    uid, token = _link(user)

    assert _confirm(browser, uid, token).status_code == 204
    assert other.get(ME_URL).status_code == 200


@pytest.mark.django_db
def test_weak_reset_password_keeps_link_usable(browser: Browser, user) -> None:
    uid, token = _link(user)

    weak = _confirm(browser, uid, token, new_password="owner@example.com")

    assert weak.status_code == 400
    assert "new_password" in weak.json()
    user.refresh_from_db()
    assert user.check_password(PASSWORD)
    assert _confirm(browser, uid, token).status_code == 204


@pytest.mark.django_db
def test_reset_service_raises_domain_errors(user) -> None:
    uid, token = _link(user)

    with pytest.raises(DjangoValidationError):
        services.reset_password(uidb64=uid, token=token, new_password="password")
    with pytest.raises(services.InvalidPasswordResetLink):
        services.reset_password(uidb64=uid, token="bad-token", new_password=NEW_PASSWORD)


@pytest.mark.django_db(transaction=True)
def test_concurrent_reset_waits_for_row_lock_and_cannot_reuse_link() -> None:
    """A second request holding the same link blocks on the row lock, then fails.

    The main thread plays the first request: it locks the user row, the worker thread
    starts a reset with the same link and must block, then the main thread commits a new
    password. Once released, the worker re-reads the row, sees the new hash, and the
    token no longer validates.
    """
    user = User.objects.create_user(email="race@example.com", password=PASSWORD)
    uid, token = _link(user)
    outcome: dict[str, object] = {}

    def second_request() -> None:
        try:
            services.reset_password(uidb64=uid, token=token, new_password="Second-Request-Pass-37")
            outcome["result"] = "reset"
        except services.InvalidPasswordResetLink:
            outcome["result"] = "invalid"
        except Exception as exc:
            outcome["result"] = exc
        finally:
            connections.close_all()

    worker = threading.Thread(target=second_request)
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        assert default_token_generator.check_token(locked, token)
        worker.start()
        worker.join(timeout=1.0)
        blocked = worker.is_alive()
        services.set_user_password(locked, NEW_PASSWORD)
    worker.join(timeout=10.0)

    assert blocked, "second reset did not wait for the row lock"
    assert not worker.is_alive()
    assert outcome["result"] == "invalid"
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
