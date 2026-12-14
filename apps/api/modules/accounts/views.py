"""Session authentication endpoints under ``/api/auth/``.

Every unsafe method on these views enforces Django CSRF, including for anonymous
callers. DRF's ``SessionAuthentication`` only checks CSRF for authenticated users, so
register, login, logout and password reset would otherwise accept cross-site posts.

Public endpoints (csrf, register, login, logout, password reset and confirm) are
explicit exceptions to the authenticated-by-default API policy.
"""

from django.contrib.auth import login, logout, update_session_auth_hash
from django.middleware.csrf import get_token
from django.utils.cache import add_never_cache_headers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.authentication import CSRFCheck
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import services
from .serializers import (
    CsrfTokenSerializer,
    DetailSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
    UserUpdateSerializer,
)
from .throttles import EmailRateThrottle

REGISTER_ACCEPTED = "Registration received. Check your email for next steps."
RESET_ACCEPTED = "If an account exists for that email address, a password reset link has been sent."

TAGS = ["auth"]

CSRF_HEADER = OpenApiParameter(
    name="X-CSRFToken",
    type=OpenApiTypes.STR,
    location=OpenApiParameter.HEADER,
    required=True,
    description="Value of the `csrftoken` cookie, obtained from `GET /api/auth/csrf/`. "
    "Required on every unsafe request, authenticated or not.",
)
VALIDATION_ERROR = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="Validation failed. Keys are field names or `non_field_errors`; values are "
    "lists of messages.",
)
FORBIDDEN = OpenApiResponse(
    response=DetailSerializer,
    description="CSRF validation failed, or authentication is required.",
)
THROTTLED = OpenApiResponse(response=DetailSerializer, description="Too many requests.")


# The "CSRF Failed: " prefix matches DRF's convention; the client and the API docs rely on
# it to tell a CSRF failure apart from a missing session. The rest stays generic.
CSRF_FAILED = "CSRF Failed: Fetch a token from /api/auth/csrf/ and retry."


def enforce_csrf(request: Request) -> None:
    """Run Django's CSRF check regardless of authentication state.

    The response never reflects Django's failure reason, which can echo request headers
    such as ``Origin`` or ``Referer`` back to the caller.
    """
    check = CSRFCheck(lambda _request: None)
    check.process_request(request)
    if check.process_view(request, None, (), {}):
        raise PermissionDenied(CSRF_FAILED)


class CsrfEnforcedAPIView(APIView):
    """API view that checks CSRF before authentication, permissions and throttling.

    Running first means a request without a valid token is rejected with the same
    generic message for anonymous and authenticated callers (``SessionAuthentication``
    would otherwise answer first, with Django's raw reason), and never consumes a
    throttle slot.
    """

    def perform_authentication(self, request: Request) -> None:
        enforce_csrf(request)
        super().perform_authentication(request)


class CsrfTokenView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        operation_id="auth_csrf_retrieve",
        summary="Issue a CSRF token",
        description="Sets the `csrftoken` cookie and returns a masked token for the same "
        "secret. The body value differs from the cookie on every call; either is accepted "
        "in the `X-CSRFToken` header. Call before any unsafe request and again after "
        "login, which rotates the token.",
        tags=TAGS,
        auth=[],
        responses={200: CsrfTokenSerializer},
    )
    def get(self, request: Request) -> Response:
        response = Response(CsrfTokenSerializer({"csrf_token": get_token(request._request)}).data)
        add_never_cache_headers(response)
        return response


class RegisterView(CsrfEnforcedAPIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth_register"

    @extend_schema(
        operation_id="auth_register_create",
        summary="Register an account",
        description="Always answers 202 with the same body whether or not the address is "
        "already registered. Does not sign the caller in.",
        tags=TAGS,
        auth=[],
        parameters=[CSRF_HEADER],
        request=RegisterSerializer,
        responses={202: DetailSerializer, 400: VALIDATION_ERROR, 403: FORBIDDEN, 429: THROTTLED},
    )
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        services.register_user(**serializer.validated_data)
        return Response({"detail": REGISTER_ACCEPTED}, status=status.HTTP_202_ACCEPTED)


class LoginView(CsrfEnforcedAPIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle, EmailRateThrottle)
    throttle_scope = "auth_login"
    email_throttle_scope = "auth_login_email"

    @extend_schema(
        operation_id="auth_login_create",
        summary="Sign in",
        description="Starts a session. Unknown email, wrong password and inactive account "
        "return the same error. The session cookie and CSRF token are rotated.",
        tags=TAGS,
        auth=[],
        parameters=[CSRF_HEADER],
        request=LoginSerializer,
        responses={200: UserSerializer, 400: VALIDATION_ERROR, 403: FORBIDDEN, 429: THROTTLED},
    )
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        login(request, user)
        return Response(UserSerializer(user).data)


class LogoutView(CsrfEnforcedAPIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        operation_id="auth_logout_create",
        summary="Sign out",
        description="Ends the current session. Idempotent for anonymous callers.",
        tags=TAGS,
        auth=[],
        parameters=[CSRF_HEADER],
        request=None,
        responses={204: None, 403: FORBIDDEN},
    )
    def post(self, request: Request) -> Response:
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(CsrfEnforcedAPIView):
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "patch", "head", "options")

    @extend_schema(
        operation_id="auth_me_retrieve",
        summary="Get the signed-in user",
        tags=TAGS,
        responses={200: UserSerializer, 403: FORBIDDEN},
    )
    def get(self, request: Request) -> Response:
        response = Response(UserSerializer(request.user).data)
        add_never_cache_headers(response)
        return response

    @extend_schema(
        operation_id="auth_me_partial_update",
        summary="Update the signed-in user's name",
        description="Accepts only `first_name` and `last_name`. Any other key is rejected.",
        tags=TAGS,
        parameters=[CSRF_HEADER],
        request=UserUpdateSerializer,
        responses={200: UserSerializer, 400: VALIDATION_ERROR, 403: FORBIDDEN},
    )
    def patch(self, request: Request) -> Response:
        serializer = UserUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data)


class PasswordChangeView(CsrfEnforcedAPIView):
    permission_classes = (IsAuthenticated,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth_password_change"

    @extend_schema(
        operation_id="auth_password_change_create",
        summary="Change password",
        description="Keeps the current session signed in and invalidates every other session.",
        tags=TAGS,
        parameters=[CSRF_HEADER],
        request=PasswordChangeSerializer,
        responses={204: None, 400: VALIDATION_ERROR, 403: FORBIDDEN, 429: THROTTLED},
    )
    def post(self, request: Request) -> Response:
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        services.set_user_password(request.user, serializer.validated_data["new_password"])
        update_session_auth_hash(request, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetView(CsrfEnforcedAPIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle, EmailRateThrottle)
    throttle_scope = "auth_password_reset"
    email_throttle_scope = "auth_password_reset_email"

    @extend_schema(
        operation_id="auth_password_reset_create",
        summary="Request a password reset email",
        description="Always answers 202 with the same body. The emailed link points to "
        "`{FRONTEND_URL}/reset-password/:uid/:token`.",
        tags=TAGS,
        auth=[],
        parameters=[CSRF_HEADER],
        request=PasswordResetRequestSerializer,
        responses={202: DetailSerializer, 400: VALIDATION_ERROR, 403: FORBIDDEN, 429: THROTTLED},
    )
    def post(self, request: Request) -> Response:
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_password_reset(email=serializer.validated_data["email"])
        return Response({"detail": RESET_ACCEPTED}, status=status.HTTP_202_ACCEPTED)


class PasswordResetConfirmView(CsrfEnforcedAPIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth_password_reset_confirm"

    @extend_schema(
        operation_id="auth_password_reset_confirm_create",
        summary="Set a new password from a reset link",
        description="Consumes the `uid` and `token` from the reset link. Invalid, expired "
        "and already-used links return the same error. Does not sign the caller in; all "
        "existing sessions for the account are invalidated.",
        tags=TAGS,
        auth=[],
        parameters=[CSRF_HEADER],
        request=PasswordResetConfirmSerializer,
        responses={204: None, 400: VALIDATION_ERROR, 403: FORBIDDEN, 429: THROTTLED},
    )
    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)
