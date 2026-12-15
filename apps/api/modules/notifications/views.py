from django.core import signing
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.campaigns.models import Campaign
from modules.leads.models import Lead
from modules.questionnaires.serializers import Strict

from .models import Delivery
from .tasks import audience


class Schedule(Strict):
    notify_at = s.DateTimeField(
        allow_null=True, help_text="Future ISO timestamp or null to cancel."
    )


class DeliveryCount(s.Serializer):
    kind = s.CharField()
    state = s.CharField()
    total = s.IntegerField()


class EmailSummary(Schedule):
    announced_at = s.DateTimeField(allow_null=True)
    eligible = s.IntegerField()
    deliveries = DeliveryCount(many=True)


def summary(campaign):
    counts = (
        Delivery.objects.filter(lead__campaign=campaign)
        .values("kind", "state")
        .annotate(total=Count("pk"))
    )
    return Response(
        {
            "notify_at": campaign.notify_at,
            "announced_at": campaign.announced_at,
            "eligible": audience(campaign).count(),
            "deliveries": list(counts),
        }
    )


@method_decorator(never_cache, name="dispatch")
class EmailSettings(APIView):
    @extend_schema(responses=EmailSummary)
    def get(self, request, pk):
        return summary(get_object_or_404(Campaign.objects.for_owner(request.user), pk=pk))

    @extend_schema(request=Schedule, responses={200: EmailSummary, 409: None})
    @transaction.atomic
    def put(self, request, pk):
        campaign = get_object_or_404(
            Campaign.objects.for_owner(request.user).select_for_update(), pk=pk
        )
        data = Schedule(data=request.data)
        data.is_valid(raise_exception=True)
        when = data.validated_data["notify_at"]
        if campaign.announced_at or (when and (when <= now() or not campaign.public_key)):
            return Response(
                {"detail": "Publish first and choose a future time before dispatch."}, status=409
            )
        campaign.notify_at = when
        campaign.save(update_fields=["notify_at"])
        return summary(campaign)


class Token(Strict):
    token = s.CharField(max_length=256)


class Unsubscribe(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()
    parser_classes = (JSONParser,)

    @extend_schema(request=Token, responses={204: None, 400: None})
    def post(self, request):
        data = Token(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            pk = signing.loads(data.validated_data["token"], salt="launch-unsubscribe")
        except signing.BadSignature:
            return Response(status=400)
        Lead.objects.filter(pk=pk, unsubscribed_at=None).update(unsubscribed_at=now())
        return Response(status=204)
