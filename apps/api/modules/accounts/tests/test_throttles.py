"""Throttles use the rates in settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].

DRF binds those rates at import time, so these tests use the configured values:
auth_login 10/min, auth_login_email 20/hour, auth_register 5/hour,
auth_password_reset 5/hour, auth_password_reset_email 3/hour,
auth_password_reset_confirm 10/hour, auth_password_change 10/hour.
"""

import hashlib

import pytest
from rest_framework.test import APIRequestFactory

from modules.accounts.throttles import EmailRateThrottle
from modules.accounts.views import LoginView
from modules.notifications.tasks import drain

from .support import (
    LOGIN_URL,
    NEW_PASSWORD,
    OTHER_PASSWORD,
    PASSWORD,
    PASSWORD_CHANGE_URL,
    PASSWORD_RESET_CONFIRM_URL,
    PASSWORD_RESET_URL,
    REGISTER_URL,
    Browser,
)

pytestmark = pytest.mark.django_db


def _assert_throttled(response) -> None:
    assert response.status_code == 429
    assert "Retry-After" in response


def test_login_is_throttled_per_ip(browser: Browser, user) -> None:
    for _ in range(10):
        assert browser.login(user.email, "wrong-password").status_code == 400

    # Even the right password is refused once the window is spent.
    _assert_throttled(browser.login(user.email, PASSWORD))
    assert browser.session_key is None


def test_login_ip_throttle_ignores_spoofed_forwarded_for(browser: Browser, user) -> None:
    payload = {"email": user.email, "password": "wrong-password"}
    for index in range(10):
        browser.post(LOGIN_URL, payload, HTTP_X_FORWARDED_FOR=f"203.0.113.{index}")

    _assert_throttled(browser.post(LOGIN_URL, payload, HTTP_X_FORWARDED_FOR="198.51.100.1"))


def test_login_is_throttled_per_email_across_ips(browser: Browser, user) -> None:
    payload = {"email": user.email, "password": "wrong-password"}
    # Two client IPs, ten attempts each: under the per-IP limit, at the per-email limit.
    for addr in ("10.0.0.1", "10.0.0.2"):
        for _ in range(10):
            assert browser.post(LOGIN_URL, payload, REMOTE_ADDR=addr).status_code == 400

    # A fresh IP and a different spelling of the same address are still refused.
    response = browser.post(
        LOGIN_URL, {"email": " OWNER@Example.com ", "password": PASSWORD}, REMOTE_ADDR="10.0.0.3"
    )
    _assert_throttled(response)


def test_login_email_throttle_does_not_block_other_accounts(browser: Browser, user, other_user):
    payload = {"email": user.email, "password": "wrong-password"}
    for addr in ("10.0.0.1", "10.0.0.2"):
        for _ in range(10):
            browser.post(LOGIN_URL, payload, REMOTE_ADDR=addr)

    response = browser.post(
        LOGIN_URL,
        {"email": other_user.email, "password": OTHER_PASSWORD},
        REMOTE_ADDR="10.0.0.3",
    )
    assert response.status_code == 200


def test_register_is_throttled_per_ip(browser: Browser) -> None:
    for index in range(5):
        response = browser.post(
            REGISTER_URL, {"email": f"person{index}@example.com", "password": PASSWORD}
        )
        assert response.status_code == 202

    _assert_throttled(
        browser.post(REGISTER_URL, {"email": "late@example.com", "password": PASSWORD})
    )


def test_password_reset_is_throttled_per_ip(browser: Browser, mailoutbox) -> None:
    for index in range(5):
        response = browser.post(PASSWORD_RESET_URL, {"email": f"person{index}@example.com"})
        assert response.status_code == 202

    _assert_throttled(browser.post(PASSWORD_RESET_URL, {"email": "late@example.com"}))


def test_password_reset_is_throttled_per_email_across_ips(
    browser: Browser, user, mailoutbox
) -> None:
    spellings = ["owner@example.com", "OWNER@example.com", " Owner@Example.COM "]
    for index, email in enumerate(spellings):
        response = browser.post(PASSWORD_RESET_URL, {"email": email}, REMOTE_ADDR=f"10.0.1.{index}")
        assert response.status_code == 202

    _assert_throttled(
        browser.post(PASSWORD_RESET_URL, {"email": user.email}, REMOTE_ADDR="10.0.1.99")
    )
    assert not mailoutbox
    drain()
    assert len(mailoutbox) == 3


def test_password_reset_confirm_is_throttled(browser: Browser) -> None:
    payload = {"uid": "bad", "token": "bad", "new_password": NEW_PASSWORD}
    for _ in range(10):
        assert browser.post(PASSWORD_RESET_CONFIRM_URL, payload).status_code == 400

    _assert_throttled(browser.post(PASSWORD_RESET_CONFIRM_URL, payload))


def test_password_change_is_throttled(signed_in: Browser) -> None:
    payload = {"current_password": "wrong-password", "new_password": NEW_PASSWORD}
    for _ in range(10):
        assert signed_in.post(PASSWORD_CHANGE_URL, payload).status_code == 400

    _assert_throttled(signed_in.post(PASSWORD_CHANGE_URL, payload))


def test_email_throttle_key_is_a_digest_not_the_address() -> None:
    request = APIRequestFactory().post(LOGIN_URL, {"email": " Owner@Example.com "}, format="json")
    view = LoginView()
    throttle = EmailRateThrottle()
    throttle.scope = view.email_throttle_scope
    drf_request = view.initialize_request(request)

    key = throttle.get_cache_key(drf_request, view)

    digest = hashlib.sha256(b"owner@example.com").hexdigest()
    assert key == f"throttle_auth_login_email_{digest}"
    assert "example.com" not in key


@pytest.mark.parametrize("data", [{}, {"email": ""}, {"email": "   "}, {"email": ["a@b.c"]}])
def test_email_throttle_skips_requests_without_usable_email(data: dict) -> None:
    request = APIRequestFactory().post(LOGIN_URL, data, format="json")
    view = LoginView()
    throttle = EmailRateThrottle()
    throttle.scope = view.email_throttle_scope

    assert throttle.get_cache_key(view.initialize_request(request), view) is None
