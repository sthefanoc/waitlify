import pytest
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from modules.accounts.models import User


class _DefaultPolicyView(APIView):
    """A view relying entirely on the project-wide DRF defaults."""

    def get(self, request: Request) -> Response:
        return Response({"ok": True})


def test_views_require_authentication_by_default() -> None:
    request = APIRequestFactory().get("/protected/")

    response = _DefaultPolicyView.as_view()(request)

    assert response.status_code == 403


@pytest.mark.django_db
def test_authenticated_users_pass_default_policy() -> None:
    user = User.objects.create_user(email="policy-user@example.com")
    request = APIRequestFactory().get("/protected/")
    force_authenticate(request, user=user)

    response = _DefaultPolicyView.as_view()(request)

    assert response.status_code == 200


def test_session_authentication_is_the_only_default() -> None:
    from rest_framework.authentication import SessionAuthentication

    assert [type(auth) for auth in _DefaultPolicyView().get_authenticators()] == [
        SessionAuthentication
    ]
