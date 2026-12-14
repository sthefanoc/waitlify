"""Test helpers for account tests.

``Browser`` drives the real middleware stack with Django's CSRF checks enforced, the way
a single-page app would: it fetches ``/api/auth/csrf/``, keeps cookies between requests
and echoes the ``csrftoken`` cookie in the ``X-CSRFToken`` header.
"""

import re

from rest_framework.test import APIClient

CSRF_URL = "/api/auth/csrf/"
REGISTER_URL = "/api/auth/register/"
LOGIN_URL = "/api/auth/login/"
LOGOUT_URL = "/api/auth/logout/"
ME_URL = "/api/auth/me/"
PASSWORD_CHANGE_URL = "/api/auth/password/change/"
PASSWORD_RESET_URL = "/api/auth/password/reset/"
PASSWORD_RESET_CONFIRM_URL = "/api/auth/password/reset/confirm/"

PASSWORD = "Correct-Horse-Battery-41"
OTHER_PASSWORD = "Violet-Lantern-Harbor-73"
NEW_PASSWORD = "Granite-Meadow-Compass-58"

_RESET_LINK = re.compile(r"/reset-password/(?P<uid>[^/\s]+)/(?P<token>[^/\s]+)")


class Browser:
    def __init__(self, remote_addr: str = "127.0.0.1") -> None:
        self.client = APIClient(enforce_csrf_checks=True, REMOTE_ADDR=remote_addr)
        self.fetch_csrf()

    def fetch_csrf(self) -> None:
        response = self.client.get(CSRF_URL)
        assert response.status_code == 200

    @property
    def csrf_token(self) -> str:
        return self.client.cookies["csrftoken"].value

    @property
    def session_key(self) -> str | None:
        morsel = self.client.cookies.get("sessionid")
        return morsel.value if morsel is not None and morsel.value else None

    @staticmethod
    def _extra(token: str | None, extra: dict) -> dict:
        if token is not None:
            extra.setdefault("HTTP_X_CSRFTOKEN", token)
        return extra

    def get(self, path: str, **extra):
        return self.client.get(path, **extra)

    def post(self, path: str, data: dict | None = None, *, csrf: bool = True, **extra):
        token = self.csrf_token if csrf else None
        return self.client.post(path, data or {}, format="json", **self._extra(token, extra))

    def patch(self, path: str, data: dict | None = None, *, csrf: bool = True, **extra):
        token = self.csrf_token if csrf else None
        return self.client.patch(path, data or {}, format="json", **self._extra(token, extra))

    def login(self, email: str, password: str):
        return self.post(LOGIN_URL, {"email": email, "password": password})


def reset_link_parts(message) -> tuple[str, str]:
    """Return ``(uid, token)`` from a password reset email."""
    match = _RESET_LINK.search(message.body)
    assert match is not None, "no reset link in message"
    return match["uid"], match["token"]
