from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.campaigns.models import Campaign
from modules.campaigns.views import csrf, denied, missing

from .serializers import Document
from .services import replace, snapshot

read = {200: Document, 403: denied, 404: missing}


@method_decorator(never_cache, name="dispatch")
class Questionnaire(APIView):
    parser_classes = (JSONParser,)

    @extend_schema(responses=read, description="Read ordered owner questions and current revision.")
    def get(self, request, pk):
        campaign = get_object_or_404(Campaign.objects.for_owner(request.user), pk=pk)
        return Response(snapshot(campaign.questions.all()))

    @extend_schema(
        request=Document,
        parameters=[csrf],
        responses={
            **read,
            400: OpenApiResponse(dict, description="Invalid configuration or ID"),
            409: OpenApiResponse(dict, description="Reload stale revision"),
        },
        description="""Replace up to 25 questions in array order using GET revision.
        Omit id to create, omit rows to delete.
        Type changes allocate new IDs.
        Text limits default to 200 short or 2000 long (also maxima), otherwise null.
        Only choices take 2-12 unique options.
        Plain strings without angle brackets.
        Published changes are live immediately.""",
    )
    @transaction.atomic
    def put(self, request, pk):
        campaign = get_object_or_404(
            Campaign.objects.for_owner(request.user).select_for_update(), pk=pk
        )
        data = Document(data=request.data)
        data.is_valid(raise_exception=True)
        rows = list(campaign.questions.all())
        if snapshot(rows)["revision"] != data.validated_data["revision"]:
            return Response({"detail": "Questionnaire changed. Reload before editing."}, status=409)
        return Response(replace(campaign, rows, data.validated_data["questions"]))
