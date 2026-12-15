import hashlib
import json

import stripe
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers as s
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from modules.campaigns.models import Campaign
from modules.campaigns.views import csrf
from modules.questionnaires.serializers import Strict

from . import provider
from .models import Connection, Payment, Price
from .serializers import Quote
from .tasks import receive, refresh


class SettingsInput(Strict):
    price = Quote(allow_null=True)


class PaymentSummary(SettingsInput):
    connection = s.CharField()


class Redirect(s.Serializer):
    url = s.URLField()


@method_decorator(never_cache, name="dispatch")
class Settings(APIView):
    def campaign(self, request, pk):
        return get_object_or_404(Campaign.objects.for_owner(request.user), pk=pk)

    @extend_schema(responses=PaymentSummary)
    def get(self, request, pk):
        campaign = self.campaign(request, pk)
        connection = Connection.objects.filter(owner=request.user).first()
        state = "unlinked"
        if connection:
            state = "ready" if provider.sync(connection) else "restricted"
        return Response(
            {
                "connection": state,
                "price": Quote(campaign.price).data if hasattr(campaign, "price") else None,
            }
        )

    @extend_schema(parameters=[csrf], request=None, responses=Redirect)
    def post(self, request, pk):
        self.campaign(request, pk)
        try:
            url = provider.onboard(
                request.user, Connection.objects.filter(owner=request.user).first()
            )
        except (stripe.StripeError, provider.Unavailable):
            return Response({"detail": "Stripe test onboarding unavailable."}, status=503)
        return Response({"url": url})

    @extend_schema(parameters=[csrf], request=SettingsInput, responses={204: None})
    def put(self, request, pk):
        self.campaign(request, pk)
        data = SettingsInput(data=request.data)
        data.is_valid(raise_exception=True)
        price = data.validated_data["price"]
        if price:
            connection = Connection.objects.filter(owner=request.user).first()
            if not connection or not provider.sync(connection):
                return Response({"detail": "Finish Stripe onboarding first."}, status=409)
        with transaction.atomic():
            campaign = get_object_or_404(
                Campaign.objects.for_owner(request.user).select_for_update(), pk=pk
            )
            if price:
                Price.objects.update_or_create(campaign=campaign, defaults=price)
            else:
                Price.objects.filter(campaign=campaign).delete()
        return Response(status=204)


class Public(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)


class Webhook(Public):
    @extend_schema(
        request=dict,
        responses={204: None, 400: None},
        parameters=[
            OpenApiParameter("Stripe-Signature", str, OpenApiParameter.HEADER, required=True)
        ],
    )
    def post(self, request):
        secret = settings.STRIPE_WEBHOOK_SECRET
        if not secret:
            return Response(status=503)
        try:
            raw = request.body.decode()
            stripe.WebhookSignature.verify_header(
                raw, request.headers.get("Stripe-Signature", ""), secret, tolerance=300
            )
            receive(json.loads(raw))
        except (stripe.SignatureVerificationError, ValueError, KeyError, TypeError, AttributeError):
            return Response(status=400)
        return Response(status=204)


class Lookup(Strict):
    token = s.RegexField(r"^[a-f0-9]{64}$")
    resume = s.BooleanField(default=False)


class StatusResult(s.Serializer):
    state = s.CharField()
    url = s.URLField(allow_null=True)


class LookupThrottle(AnonRateThrottle):
    scope = "checkout"
    rate = "30/min"


@method_decorator(never_cache, name="dispatch")
class Status(Public):
    throttle_classes = (LookupThrottle,)

    @extend_schema(request=Lookup, responses=StatusResult)
    def post(self, request):
        data = Lookup(data=request.data)
        data.is_valid(raise_exception=True)
        payment = get_object_or_404(
            Payment, digest=hashlib.sha256(data.validated_data["token"].encode()).hexdigest()
        )
        url = None
        if data.validated_data["resume"] and payment.state == "pending":
            url = refresh(payment)
        return Response({"state": payment.state, "url": url})
