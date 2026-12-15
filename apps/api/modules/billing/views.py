import json

import stripe
from django.conf import settings
from django.db import transaction
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiParameter, extend_schema
from kombu.exceptions import OperationalError
from rest_framework import serializers as s
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Receipt, Subscription
from .policy import PLANS, plan, usage
from .tasks import Unavailable, link, update


class Action(s.Serializer):
    action = s.ChoiceField(choices=["checkout", "portal"])


class BillingSummary(s.Serializer):
    plan = s.CharField()
    plans = s.DictField(child=s.DictField(child=s.IntegerField()))
    used = s.DictField(child=s.IntegerField())
    status = s.CharField()
    ends = s.DateTimeField(allow_null=True)
    grace = s.DateTimeField(allow_null=True)
    cancel = s.BooleanField()
    portal = s.BooleanField()


class Destination(s.Serializer):
    url = s.URLField()


@method_decorator(never_cache, name="dispatch")
class Billing(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(responses=BillingSummary)
    def get(self, request):
        owner = request.user.pk
        row = Subscription.objects.filter(pk=owner).first() or Subscription()
        return Response(
            BillingSummary(
                {
                    "plan": plan(row),
                    "plans": PLANS,
                    "used": {k: usage(owner, k) for k in PLANS["Free"]},
                    "status": row.status,
                    "ends": row.ends,
                    "grace": row.grace,
                    "cancel": row.cancel,
                    "portal": bool(row.customer),
                }
            ).data
        )

    @extend_schema(
        request=Action,
        responses={200: Destination, 409: dict, 503: dict},
        parameters=[OpenApiParameter("X-CSRFToken", str, OpenApiParameter.HEADER, required=True)],
    )
    def post(self, request):
        data = Action(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            url = link(request.user, data.validated_data["action"])
        except (Unavailable, stripe.StripeError):
            return Response({"detail": "Billing unavailable. Please retry later."}, status=503)
        if not url:
            return Response(
                {"detail": "Subscription exists. Refresh and manage billing."}, status=409
            )
        return Response({"url": url})


class Hook(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    @extend_schema(
        request=dict,
        responses={204: None, 400: None, 503: None},
        parameters=[
            OpenApiParameter("Stripe-Signature", str, OpenApiParameter.HEADER, required=True)
        ],
    )
    def post(self, request):
        secret = settings.BILLING_WEBHOOK_SECRET
        if not secret:
            return Response(status=503)
        try:
            raw = request.body.decode()
            stripe.WebhookSignature.verify_header(
                raw, request.headers.get("Stripe-Signature", ""), secret, tolerance=300
            )
            event = json.loads(raw)
            if event["livemode"] is not False or event.get("account"):
                return Response(status=400)
            customer = event["data"]["object"].get("customer")
            if not customer or not isinstance(customer, str):
                return Response(status=204)
            row = Subscription.objects.filter(customer=customer).first()
            with transaction.atomic():
                if row and Receipt.objects.get_or_create(event=event["id"])[1]:
                    update.apply_async(args=[str(row.pk)], retry=False)
        except OperationalError:
            return Response(status=503)
        except (stripe.SignatureVerificationError, ValueError, KeyError, TypeError, AttributeError):
            return Response(status=400)
        return Response(status=204)
