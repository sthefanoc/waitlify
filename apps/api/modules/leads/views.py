from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_field
from rest_framework import serializers as s
from rest_framework.exceptions import ParseError, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from modules.accounts.managers import canonicalize_email
from modules.payments.models import Payment
from modules.payments.serializers import Quote
from modules.payments.tasks import refresh
from modules.questionnaires.models import LIMIT
from modules.questionnaires.serializers import Plain, Strict

from .services import register


class VisitorThrottle(AnonRateThrottle):
    scope = "registration"
    rate = "20/min"


@extend_schema_field(
    {
        "oneOf": [
            {"type": "string", "maxLength": 2000},
            {"type": "boolean"},
            {
                "type": "array",
                "items": {"type": "string", "maxLength": 80},
                "minItems": 1,
                "maxItems": 12,
                "uniqueItems": True,
            },
        ]
    }
)
class AnswerValue(s.JSONField):
    pass


class Submission(Strict):
    question = s.RegexField(r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")
    value = AnswerValue()


@extend_schema_field({"type": "boolean", "enum": [True]})
class Consent(s.JSONField):
    pass


@extend_schema_field({"type": "boolean"})
class LaunchOptIn(s.JSONField):
    pass


class RegistrationData(Strict):
    price = Quote(required=False)
    token = s.RegexField(r"^[a-f0-9]{64}$", required=False)
    launch_opt_in = LaunchOptIn(default=False)

    def validate_launch_opt_in(self, value):
        if type(value) is not bool:
            raise ValidationError("Expected boolean.")
        return value

    name = Plain(max_length=120)
    email = s.EmailField(max_length=254)
    consent = Consent(help_text="Must be literal true for waitlist processing.")
    revision = s.RegexField(r"^[0-9a-f]{64}$")
    answers = Submission(many=True, max_length=LIMIT)

    def validate_email(self, value):
        email = canonicalize_email(value)
        if len(email) > 254 or not email.isascii():
            raise ValidationError("Use an ASCII email address.")
        return email

    def validate_consent(self, value):
        if value is not True:
            raise ValidationError("Consent required.")
        return value


class CheckoutResult(s.Serializer):
    url = s.URLField(allow_null=True)


class Result(s.Serializer):
    detail = s.CharField()


@method_decorator(never_cache, name="dispatch")
class Registration(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    parser_classes = (JSONParser,)
    throttle_classes = (VisitorThrottle,)

    @extend_schema(
        request=RegistrationData,
        description=(
            "Anonymous JSON up to 256 KiB, 20 requests/min per IP. "
            "Send current revision and question UUIDs. Omit unanswered optional questions. "
            "Use bounded text, exact option strings, distinct option lists or JSON booleans. "
            "First valid submission wins by campaign and trimmed lowercase email."
        ),
        responses={
            201: CheckoutResult,
            202: OpenApiResponse(Result, description="accepted, including retries"),
            400: OpenApiResponse(Result, description="Invalid registration or JSON"),
            404: OpenApiResponse(Result, description="Publication unavailable"),
            409: OpenApiResponse(Result, description="stale, unavailable or full"),
            413: OpenApiResponse(Result, description="Payload too large"),
            415: OpenApiResponse(Result, description="JSON required"),
            429: OpenApiResponse(Result, description="Throttled. See Retry-After."),
        },
    )
    def post(self, request, slug, public_key):
        if int(request.META.get("CONTENT_LENGTH") or 0) > 256 * 1024:
            return Response({"detail": "Too large"}, status=413)
        try:
            data = RegistrationData(data=request.data)
            data.is_valid(raise_exception=True)
            result = register(
                slug,
                public_key,
                domain_id=getattr(request, "domain_id", None),
                **data.validated_data,
            )
        except (ParseError, ValidationError, ValueError, RecursionError):
            return Response({"detail": "Check name, email, consent and answers."}, status=400)
        if isinstance(result, Payment):
            return Response({"url": refresh(result)}, status=201)
        return Response({"detail": result}, status=202 if result == "accepted" else 409)
