from functools import partial

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers as s
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from modules.billing.models import Subscription
from modules.billing.policy import PLANS, available, plan, usage

from .domains import challenge, normalize, state, zone
from .models import Campaign, CampaignDomain, ManagedName
from .tasks import verify


class DomainAction(s.Serializer):
    action = s.ChoiceField(choices=["managed", "custom", "retry", "remove"])
    hostname = s.CharField(max_length=254, required=False)
    id = s.UUIDField(required=False)


class DomainItem(s.Serializer):
    id = s.UUIDField()
    kind = s.CharField()
    hostname = s.CharField()
    state = s.CharField()
    proof = s.UUIDField(allow_null=True)
    expires = s.DateTimeField(allow_null=True)
    error = s.CharField()


class DomainSummary(s.Serializer):
    zone = s.CharField()
    plan = s.CharField()
    limits = s.DictField(child=s.IntegerField())
    used = s.DictField(child=s.IntegerField())
    items = DomainItem(many=True)


def summary(campaign):
    owner = campaign.owner_id
    tier = plan(Subscription.objects.filter(owner_id=owner).first())
    items = []
    for row in campaign.domains.all():
        row.state = state(row, tier == "Pro")
        if row.kind == "managed":
            row.proof = None
        items.append(row)
    return Response(
        DomainSummary(
            {
                "zone": zone(),
                "plan": tier,
                "limits": PLANS[tier],
                "used": {k: usage(owner, k) for k in ("managed", "custom")},
                "items": items,
            }
        ).data
    )


class AllocationThrottle(UserRateThrottle):
    rate = "10/hour"
    scope = "domain_allocation"

    def allow_request(self, request, view):
        if (
            request.method != "POST"
            or not isinstance(request.data, dict)
            or request.data.get("action") != "managed"
        ):
            return True
        return super().allow_request(request, view)


@method_decorator(never_cache, name="dispatch")
class Domains(APIView):
    throttle_classes = (AllocationThrottle,)
    permission_classes = (IsAuthenticated,)

    @extend_schema(responses=DomainSummary)
    def get(self, request, pk):
        return summary(get_object_or_404(Campaign.objects.for_owner(request.user), pk=pk))

    @extend_schema(
        description=(
            "Send hostname for managed (one label) or custom (full hostname). "
            "Send the mapping id for retry or remove. A successful custom claim "
            "queues DNS checks. Refresh with GET for the current state."
        ),
        request=DomainAction,
        responses={200: DomainSummary, 400: dict, 404: dict, 409: dict, 429: dict},
        parameters=[OpenApiParameter("X-CSRFToken", str, OpenApiParameter.HEADER, required=True)],
    )
    @transaction.atomic
    def post(self, request, pk):
        campaign = get_object_or_404(
            Campaign.objects.for_owner(request.user).select_for_update(), pk=pk
        )
        form = DomainAction(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        action = data["action"]
        if action in ("remove", "retry"):
            row = get_object_or_404(campaign.domains.select_for_update(), pk=data.get("id"))
            if action == "remove":
                row.delete()
                return summary(campaign)
            if (
                row.kind != "custom"
                or plan(Subscription.objects.filter(owner=request.user).first()) != "Pro"
            ):
                return Response({"detail": "Only Pro custom domains can retry."}, status=409)
            if row.expires <= now() or row.check_at is None:
                challenge(row)
            elif row.check_at > now():
                row.check_at = now()
                row.save(update_fields=["check_at"])
            else:
                return summary(campaign)
        else:
            host = normalize(data.get("hostname", ""), action)
            if not available(request.user.pk, action):
                return Response(
                    {"detail": "Domain limit reached. Remove a domain or upgrade."}, status=409
                )
            try:
                with transaction.atomic():
                    row = CampaignDomain(campaign=campaign, kind=action, hostname=host)
                    if action == "managed":
                        ManagedName.objects.create(hostname=host)
                        row.verified = True
                        row.save()
                        return summary(campaign)
                    challenge(row)
            except IntegrityError:
                return Response(
                    {"detail": "Name unavailable or campaign already has this domain type."},
                    status=409,
                )
        transaction.on_commit(partial(verify.delay, str(row.pk)), robust=True)
        return summary(campaign)
