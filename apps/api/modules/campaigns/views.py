from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny

from .models import Campaign, Status
from .serializers import CampaignSerializer, PublicPageSerializer


class CampaignPagination(PageNumberPagination):
    page_size = 20


csrf = OpenApiParameter(
    "X-CSRFToken",
    str,
    OpenApiParameter.HEADER,
    required=True,
    description="Fetch a fresh token from GET /api/auth/csrf/ after login.",
)
denied = OpenApiResponse(
    response=OpenApiTypes.OBJECT, description="Sign in and send X-CSRFToken on writes."
)
missing = OpenApiResponse(
    response=OpenApiTypes.OBJECT, description="Unknown campaign or another owner."
)
invalid = OpenApiResponse(
    response=OpenApiTypes.OBJECT, description="Invalid fields, transition or unavailable slug."
)


@method_decorator(never_cache, name="dispatch")
class OwnedCampaigns(generics.GenericAPIView):
    serializer_class = CampaignSerializer
    parser_classes = (JSONParser,)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Campaign.objects.none()
        return Campaign.objects.for_owner(self.request.user)

    def save_campaign(self, serializer, **kwargs):
        try:
            with transaction.atomic():
                if (
                    serializer.instance
                    and serializer.instance.status != Status.ACTIVE
                    and serializer.validated_data.get("status") == Status.ACTIVE
                ):
                    from modules.billing.policy import available

                    if not available(self.request.user.pk, "active"):
                        raise serializers.ValidationError(
                            {"status": "Limit reached. Pause a campaign or check billing."}
                        )
                serializer.save(**kwargs)
        except IntegrityError as exc:
            # PostgreSQL resolves races between concurrent claims of a slug.
            if getattr(exc.__cause__, "sqlstate", None) != "23505":
                raise
            raise serializers.ValidationError({"slug": ["This slug is unavailable."]}) from exc


@extend_schema_view(
    get=extend_schema(
        description="List your campaigns, newest first, 20 per page.",
        parameters=[
            OpenApiParameter("search", str, description="Name or slug contains this text."),
            OpenApiParameter("status", str, enum=Status.values),
        ],
        responses={
            200: CampaignSerializer(many=True),
            400: invalid,
            403: denied,
            404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Invalid page."),
        },
    ),
    post=extend_schema(
        parameters=[csrf],
        description="Create a draft owned by the signed-in account. Omit status or send draft.",
        responses={201: CampaignSerializer, 400: invalid, 403: denied},
    ),
)
class Collection(OwnedCampaigns, generics.ListCreateAPIView):
    pagination_class = CampaignPagination

    def filter_queryset(self, queryset):
        params = self.request.query_params
        if status := params.get("status"):
            if status not in Status.values:
                raise serializers.ValidationError({"status": ["Unknown campaign status."]})
            queryset = queryset.filter(status=status)
        if term := params.get("search", "").strip():
            queryset = queryset.filter(Q(name__icontains=term) | Q(slug__icontains=term))
        return queryset

    def perform_create(self, serializer):
        self.save_campaign(serializer, owner=self.request.user)


@extend_schema_view(
    get=extend_schema(responses={200: CampaignSerializer, 403: denied, 404: missing}),
    patch=extend_schema(
        parameters=[csrf],
        description="Edit fields or select a status from transitions.",
        responses={200: CampaignSerializer, 400: invalid, 403: denied, 404: missing},
    ),
    delete=extend_schema(
        parameters=[csrf],
        description="Delete permanently and release the slug.",
        responses={204: None, 403: denied, 404: missing},
    ),
)
class Detail(OwnedCampaigns, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ("get", "patch", "delete", "head", "options")

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.method in ("PATCH", "DELETE"):
            return queryset.select_for_update()
        return queryset

    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)

    def perform_update(self, serializer):
        self.save_campaign(serializer)

    def perform_destroy(self, instance):
        if instance.leads.filter(reservation="pending").exists():
            raise serializers.ValidationError("Wait for open checkouts to settle.")
        super().perform_destroy(instance)

    @transaction.atomic
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)


@method_decorator(never_cache, name="dispatch")
class PublicPage(generics.RetrieveAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = PublicPageSerializer
    lookup_field = "public_key"

    def get_queryset(self):
        return Campaign.objects.filter(status=Status.ACTIVE, slug=self.kwargs["slug"].lower())

    @extend_schema(
        description="Anonymous published page. Use the slug and key from public_path.",
        responses={
            200: PublicPageSerializer,
            404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Page unavailable."),
        },
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
