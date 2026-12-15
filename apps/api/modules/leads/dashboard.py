from datetime import date

from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.campaigns.models import Campaign
from modules.questionnaires.serializers import OwnerQuestion, Strict

from .reporting import analytics, export_rows, filtered, with_history


class Definition(OwnerQuestion):
    id = s.CharField(max_length=36)
    position = s.IntegerField(min_value=0)


class Filters(Strict):
    search = s.CharField(max_length=254, allow_blank=True, required=False)
    start = s.DateField(required=False)
    end = s.DateField(required=False)
    sort = s.ChoiceField(
        choices=["consented_at", "-consented_at", "name", "email"], default="-consented_at"
    )
    definition = Definition(required=False)
    selection = s.CharField(required=False, max_length=80)

    def validate(self, data):
        if data.get("end", date.max) < data.get("start", date.min) or data.get("end") == date.max:
            raise s.ValidationError("Invalid UTC date range.")
        if "selection" in data:
            q = data.get("definition", {})
            allowed = ["true", "false"] if q.get("kind") == "boolean" else q.get("options", [])
            if data["selection"] not in allowed:
                raise s.ValidationError("Unknown selection.")
        return data


class SearchFilters(Filters):
    page = s.IntegerField(default=1, min_value=1, max_value=100000000)
    size = s.IntegerField(default=20, min_value=1, max_value=100)


class LeadRow(s.Serializer):
    reservation = s.CharField()
    id = s.UUIDField()
    name = s.CharField()
    email = s.EmailField()
    consented_at = s.DateTimeField()


class Results(s.Serializer):
    total = s.IntegerField()
    rows = LeadRow(many=True)


class SavedAnswer(s.Serializer):
    definition = Definition()
    value = s.JSONField()


class LeadDetail(LeadRow):
    history = SavedAnswer(many=True)


class Day(s.Serializer):
    day = s.DateField()
    count = s.IntegerField()


class Summary(s.Serializer):
    definition = Definition()
    answered = s.IntegerField()
    counts = s.DictField(child=s.IntegerField())


class Report(s.Serializer):
    total = s.IntegerField()
    capacity = s.IntegerField(allow_null=True)
    utilization = s.FloatField(allow_null=True)
    days = Day(many=True)
    questions = Summary(many=True)


@method_decorator(never_cache, name="dispatch")
class OwnerView(APIView):
    parser_classes = (JSONParser,)

    def campaign(self):
        return get_object_or_404(
            Campaign.objects.for_owner(self.request.user), pk=self.kwargs["pk"]
        )

    def query(self, schema):
        campaign = self.campaign()
        params = schema(data=self.request.data)
        params.is_valid(raise_exception=True)
        return filtered(campaign, params.validated_data), params.validated_data


class Search(OwnerView):
    @extend_schema(request=SearchFilters, responses=Results)
    def post(self, request, pk):
        rows, params = self.query(SearchFilters)
        size = params["size"]
        offset = (params["page"] - 1) * size
        return Response(
            {"total": rows.count(), "rows": LeadRow(rows[offset : offset + size], many=True).data}
        )


class Inspect(OwnerView):
    @extend_schema(responses=LeadDetail)
    def get(self, request, pk, lead_id):
        row = get_object_or_404(with_history(self.campaign().leads.all()), pk=lead_id)
        return Response(LeadDetail(row).data)


class Export(OwnerView):
    @extend_schema(request=Filters, responses={(200, "text/csv"): OpenApiTypes.BINARY})
    def post(self, request, pk):
        rows, _ = self.query(Filters)
        response = StreamingHttpResponse(export_rows(rows), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="leads.csv"'
        return response


class Analytics(OwnerView):
    @extend_schema(responses=Report)
    def get(self, request, pk):
        return Response(analytics(self.campaign()))
