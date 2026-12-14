import pytest
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.accounts.views import CSRF_FAILED

from .support import (
    CSRF_URL,
    LOGIN_URL,
    LOGOUT_URL,
    ME_URL,
    PASSWORD,
    PASSWORD_CHANGE_URL,
    PASSWORD_RESET_CONFIRM_URL,
    PASSWORD_RESET_URL,
    REGISTER_URL,
    Browser,
)

pytestmark = pytest.mark.django_db

ANONYMOUS_POSTS = [
    (REGISTER_URL, {"email": "new@example.com", "password": PASSWORD}),
    (LOGIN_URL, {"email": "owner@example.com", "password": PASSWORD}),
    (LOGOUT_URL, {}),
    (PASSWORD_RESET_URL, {"email": "owner@example.com"}),
    (PASSWORD_RESET_CONFIRM_URL, {"uid": "x", "token": "y", "new_password": PASSWORD}),
]


def _assert_generic_csrf_failure(response) -> None:
    assert response.status_code == 403
    assert response.json() == {"detail": CSRF_FAILED}


def test_csrf_endpoint_sets_cookie_and_returns_token() -> None:
    client = APIClient(enforce_csrf_checks=True)

    response = client.get(CSRF_URL)

    assert response.status_code == 200
    assert response.json()["csrf_token"]
    assert client.cookies["csrftoken"].value
    assert "no-cache" in response["Cache-Control"]


@pytest.mark.parametrize(("path", "payload"), ANONYMOUS_POSTS)
def test_anonymous_post_without_token_is_rejected(user, path: str, payload: dict) -> None:
    response = Browser().post(path, payload, csrf=False)

    _assert_generic_csrf_failure(response)


@pytest.mark.parametrize(("path", "payload"), ANONYMOUS_POSTS)
def test_anonymous_post_without_cookie_is_rejected(user, path: str, payload: dict) -> None:
    client = APIClient(enforce_csrf_checks=True)

    response = client.post(path, payload, format="json", HTTP_X_CSRFTOKEN="a" * 32)

    _assert_generic_csrf_failure(response)


@pytest.mark.parametrize(("path", "payload"), ANONYMOUS_POSTS)
def test_anonymous_post_with_wrong_token_is_rejected(user, path: str, payload: dict) -> None:
    response = Browser().post(path, payload, csrf=False, HTTP_X_CSRFTOKEN="b" * 32)

    _assert_generic_csrf_failure(response)


def test_rejected_login_does_not_create_session(user) -> None:
    browser = Browser()

    browser.post(LOGIN_URL, {"email": user.email, "password": PASSWORD}, csrf=False)

    assert browser.session_key is None
    assert browser.get(ME_URL).status_code == 403


def test_rejected_register_does_not_create_user(db) -> None:
    Browser().post(REGISTER_URL, {"email": "new@example.com", "password": PASSWORD}, csrf=False)

    assert not User.objects.filter(email="new@example.com").exists()


def test_failure_reason_is_not_reflected(user) -> None:
    origin = "https://attacker.invalid"

    response = Browser().post(
        LOGIN_URL, {"email": user.email, "password": PASSWORD}, HTTP_ORIGIN=origin
    )

    _assert_generic_csrf_failure(response)
    assert b"attacker.invalid" not in response.content
    assert b"Origin" not in response.content


def test_anonymous_post_with_token_is_accepted(user) -> None:
    response = Browser().login(user.email, PASSWORD)

    assert response.status_code == 200


def test_authenticated_unsafe_requests_require_token(signed_in: Browser, user) -> None:
    patch = signed_in.patch(ME_URL, {"first_name": "Mallory"}, csrf=False)
    change = signed_in.post(
        PASSWORD_CHANGE_URL,
        {"current_password": PASSWORD, "new_password": "Unused-Sapphire-Turtle-19"},
        csrf=False,
    )
    logout = signed_in.post(LOGOUT_URL, csrf=False)

    for response in (patch, change, logout):
        _assert_generic_csrf_failure(response)
    user.refresh_from_db()
    assert user.first_name == "Olive"
    assert user.check_password(PASSWORD)
    assert signed_in.get(ME_URL).status_code == 200


def test_authenticated_requests_reject_reflected_origin(signed_in: Browser) -> None:
    response = signed_in.patch(
        ME_URL, {"first_name": "Mallory"}, HTTP_ORIGIN="https://attacker.invalid"
    )

    _assert_generic_csrf_failure(response)
    assert b"attacker.invalid" not in response.content


def test_authenticated_safe_requests_do_not_need_token(signed_in: Browser) -> None:
    assert signed_in.get(ME_URL).status_code == 200


def test_login_rotates_csrf_token(user) -> None:
    browser = Browser()
    before = browser.csrf_token

    browser.login(user.email, PASSWORD)

    assert browser.csrf_token != before
    # The pre-login token no longer passes.
    stale = browser.patch(ME_URL, {"first_name": "Stale"}, csrf=False, HTTP_X_CSRFTOKEN=before)
    _assert_generic_csrf_failure(stale)
    assert browser.patch(ME_URL, {"first_name": "Fresh"}).status_code == 200


def test_csrf_is_checked_before_throttling(user) -> None:
    browser = Browser()
    payload = {"email": user.email, "password": "wrong-password"}

    # auth_login allows 10/min per client IP; failed CSRF must not consume it.
    for _ in range(15):
        _assert_generic_csrf_failure(browser.post(LOGIN_URL, payload, csrf=False))

    assert browser.login(user.email, PASSWORD).status_code == 200


def test_register_csrf_failures_do_not_consume_throttle(db) -> None:
    browser = Browser()

    for index in range(8):
        response = browser.post(
            REGISTER_URL, {"email": f"x{index}@example.com", "password": PASSWORD}, csrf=False
        )
        _assert_generic_csrf_failure(response)

    response = browser.post(REGISTER_URL, {"email": "real@example.com", "password": PASSWORD})
    assert response.status_code == 202
