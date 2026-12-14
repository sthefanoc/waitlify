from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.settings import api_settings

from . import services
from .managers import canonicalize_email
from .models import User

INVALID_CREDENTIALS = "Unable to sign in with the provided email and password."
INVALID_RESET_LINK = "The password reset link is invalid or has expired."


def _password_field() -> serializers.CharField:
    return serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128, style={"input_type": "password"}
    )


def _run_password_validators(password: str, user: User, field: str) -> None:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({field: list(exc.messages)}) from exc


class DetailSerializer(serializers.Serializer):
    detail = serializers.CharField(read_only=True)


class CsrfTokenSerializer(serializers.Serializer):
    csrf_token = serializers.CharField(read_only=True)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name")
        read_only_fields = fields


class UserUpdateSerializer(serializers.ModelSerializer):
    """Profile update. Only ``first_name`` and ``last_name`` are accepted; any other key
    is rejected rather than silently ignored."""

    class Meta:
        model = User
        fields = ("first_name", "last_name")

    def validate(self, attrs):
        unknown = sorted(set(self.initial_data) - set(self.fields))
        if unknown:
            raise serializers.ValidationError(
                {key: ["This field cannot be updated."] for key in unknown}
            )
        return attrs

    def update(self, instance: User, validated_data) -> User:
        # Never a full-row save: see services.update_profile.
        return services.update_profile(instance, **validated_data)


def _name_field() -> serializers.CharField:
    return serializers.CharField(max_length=150, required=False, allow_blank=True, default="")


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = _password_field()
    first_name = _name_field()
    last_name = _name_field()

    def validate_email(self, value: str) -> str:
        return canonicalize_email(value)

    def validate(self, attrs):
        # Validation never depends on whether the address is registered.
        candidate = User(
            email=attrs["email"], first_name=attrs["first_name"], last_name=attrs["last_name"]
        )
        _run_password_validators(attrs["password"], candidate, "password")
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = _password_field()

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            username=canonicalize_email(attrs["email"]),
            password=attrs["password"],
        )
        # One message for unknown email, wrong password and inactive account.
        if user is None:
            raise serializers.ValidationError(INVALID_CREDENTIALS, code="authentication_failed")
        attrs["user"] = user
        return attrs


class PasswordChangeSerializer(serializers.Serializer):
    current_password = _password_field()
    new_password = _password_field()

    def validate_current_password(self, value: str) -> str:
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        _run_password_validators(attrs["new_password"], user, "new_password")
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Shape validation only. The link and the new password are checked by
    ``services.reset_password`` while the user row is locked."""

    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    new_password = _password_field()

    def save(self, **kwargs) -> None:
        data = self.validated_data
        try:
            services.reset_password(
                uidb64=data["uid"], token=data["token"], new_password=data["new_password"]
            )
        except services.InvalidPasswordResetLink as exc:
            raise serializers.ValidationError(
                {api_settings.NON_FIELD_ERRORS_KEY: [INVALID_RESET_LINK]}, code="invalid_link"
            ) from exc
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)}) from exc
