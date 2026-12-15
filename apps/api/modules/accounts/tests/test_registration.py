"""Registration races and email delivery failures.

The concurrency tests rely on PostgreSQL's unique index behavior: a second insert of the
same key blocks until the first transaction commits, then raises ``IntegrityError``.
"""

import logging
import smtplib
import threading

import pytest
from django.db import connections, transaction

from modules.accounts import services
from modules.accounts.models import User
from modules.accounts.views import REGISTER_ACCEPTED, RESET_ACCEPTED

from .support import PASSWORD, PASSWORD_RESET_URL, REGISTER_URL, Browser

SERVICES_LOGGER = "modules.accounts.services"


# Concurrent duplicate registration ------------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_duplicate_registration_waits_for_first_commit_and_creates_one_account(
    mailoutbox,
) -> None:
    """A registration racing an uncommitted insert of the same address blocks, then
    takes the existing-account branch instead of failing or creating a second row.

    The main thread plays the first request: it inserts the user inside an open
    transaction. The worker registers the same address (in a different case) and must
    block on the unique index until the main thread commits.
    """
    outcome: dict[str, object] = {}

    def second_request() -> None:
        try:
            services.register_user(email=" Race@Example.com", password=PASSWORD)
            outcome["result"] = "ok"
        except Exception as exc:
            outcome["result"] = exc
        finally:
            connections.close_all()

    worker = threading.Thread(target=second_request)
    with transaction.atomic():
        first = User.objects.create_user(email="race@example.com", password=PASSWORD)
        worker.start()
        worker.join(timeout=1.0)
        blocked = worker.is_alive()
    worker.join(timeout=10.0)

    assert blocked, "second registration did not wait for the first insert to commit"
    assert not worker.is_alive()
    assert outcome["result"] == "ok"
    assert list(User.objects.filter(email="race@example.com").values_list("pk", flat=True)) == [
        first.pk
    ]
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ["race@example.com"]
    assert "already exists" in mailoutbox[0].body


@pytest.mark.django_db(transaction=True)
def test_simultaneous_registrations_create_one_account(mailoutbox) -> None:
    """Two registrations released together: whichever loses the race is treated as an
    existing account. Exactly one row, no errors, one welcome and one notice."""
    barrier = threading.Barrier(2)
    errors: list[BaseException] = []

    def register(email: str) -> None:
        try:
            barrier.wait(timeout=5.0)
            services.register_user(email=email, password=PASSWORD)
        except BaseException as exc:
            errors.append(exc)
        finally:
            connections.close_all()

    workers = [
        threading.Thread(target=register, args=(email,))
        for email in ("twin@example.com", "TWIN@example.com ")
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=15.0)

    assert not any(worker.is_alive() for worker in workers)
    assert errors == []
    assert User.objects.filter(email="twin@example.com").count() == 1
    assert sorted(message.subject for message in mailoutbox) == [
        "Waitlify sign-up attempt",
        "Welcome to Waitlify",
    ]
    assert all(message.to == ["twin@example.com"] for message in mailoutbox)


# Email delivery failures ----------------------------------------------------------------


@pytest.fixture
def failing_mail(monkeypatch):
    """Make every send fail with an error whose text includes the recipient address,
    so the tests can prove the address never reaches the log."""

    def send_mail(subject, body, from_email, recipients, **kwargs):
        raise smtplib.SMTPException(f"recipient refused: {recipients[0]}")

    monkeypatch.setattr(services, "send_mail", send_mail)


def _delivery_failures(caplog) -> list[logging.LogRecord]:
    return [
        record
        for record in caplog.records
        if record.name == SERVICES_LOGGER and "delivery failed" in record.getMessage()
    ]


def _assert_logged_without_personal_data(record: logging.LogRecord, user: User) -> None:
    message = record.getMessage()
    assert record.levelno == logging.ERROR
    assert f"user_id={user.pk}" in message
    assert "error=SMTPException" in message
    assert user.email not in message
    assert "@" not in message
    assert PASSWORD not in message
    assert record.exc_info is None


@pytest.mark.django_db
def test_welcome_delivery_failure_is_logged_and_response_unchanged(
    browser: Browser, failing_mail, caplog
) -> None:
    caplog.set_level(logging.ERROR, logger=SERVICES_LOGGER)

    response = browser.post(REGISTER_URL, {"email": "new@example.com", "password": PASSWORD})

    assert response.status_code == 202
    assert response.json() == {"detail": REGISTER_ACCEPTED}
    created = User.objects.get(email="new@example.com")
    [record] = _delivery_failures(caplog)
    _assert_logged_without_personal_data(record, created)
    assert "new@example.com" not in caplog.text


@pytest.mark.django_db
def test_existing_account_notice_failure_is_logged_and_response_unchanged(
    browser: Browser, user, failing_mail, caplog
) -> None:
    caplog.set_level(logging.ERROR, logger=SERVICES_LOGGER)

    response = browser.post(REGISTER_URL, {"email": user.email, "password": PASSWORD})

    assert response.status_code == 202
    assert response.json() == {"detail": REGISTER_ACCEPTED}
    assert User.objects.filter(email=user.email).count() == 1
    [record] = _delivery_failures(caplog)
    _assert_logged_without_personal_data(record, user)
    assert user.email not in caplog.text


@pytest.mark.django_db
def test_reset_delivery_failure_is_private_and_response_unchanged(
    browser: Browser, user, monkeypatch, caplog
) -> None:
    caplog.set_level(logging.ERROR, logger=SERVICES_LOGGER)

    response = browser.post(PASSWORD_RESET_URL, {"email": user.email})

    assert response.status_code == 202
    assert response.json() == {"detail": RESET_ACCEPTED}
    from modules.notifications.tasks import Delivery, drain

    def fail(self):
        raise TimeoutError(user.email)

    monkeypatch.setattr("django.core.mail.EmailMultiAlternatives.send", fail)
    drain()
    assert Delivery.objects.get().state == "unknown"
    assert user.email not in caplog.text
    assert "/reset-password/" not in caplog.text
