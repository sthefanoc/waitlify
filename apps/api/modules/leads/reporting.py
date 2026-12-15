import csv
import json
from datetime import UTC, datetime, time, timedelta
from io import StringIO

from django.contrib.postgres.expressions import ArraySubquery
from django.db.models import Case, Count, F, JSONField, OuterRef, Q, When
from django.db.models.functions import JSONObject, TruncDate

from .models import CONFIRMED, Answer


def filtered(campaign, filters):
    rows = campaign.leads.all()
    if term := filters.get("search"):
        rows = rows.filter(Q(name__icontains=term) | Q(email__icontains=term))
    if start := filters.get("start"):
        rows = rows.filter(consented_at__gte=datetime.combine(start, time.min, UTC))
    if end := filters.get("end"):
        rows = rows.filter(
            consented_at__lt=datetime.combine(end, time.min, UTC) + timedelta(days=1)
        )
    if definition := filters.get("definition"):
        match = {"answers__definition": definition}
        if "selection" in filters:
            value = filters["selection"]
            if definition["kind"] == "multiple_choice":
                match["answers__value__contains"] = [value]
            else:
                match["answers__value"] = (
                    value == "true" if definition["kind"] == "boolean" else value
                )
        rows = rows.filter(**match)
    sort = filters["sort"]
    return rows.order_by(sort, "-id" if sort.startswith("-") else "id")


def with_history(rows):
    history = (
        Answer.objects.filter(lead=OuterRef("pk"))
        .order_by("definition__position")
        .values(item=JSONObject(definition="definition", value="value"))
    )
    return rows.annotate(history=ArraySubquery(history))


def safe_cell(value):
    if value.lstrip(" \r\n\t\ufeff").lstrip().startswith(
        tuple("=+-@\uff1d\uff0b\uff0d\uff20")
    ) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def export_rows(rows):
    buffer = StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
    writer.writerow(["id", "name", "email", "registered_utc", "answers_json"])
    yield "\ufeff" + buffer.getvalue()
    for row in with_history(rows.filter(reservation__in=CONFIRMED)).iterator(chunk_size=200):
        buffer.seek(0)
        buffer.truncate()
        writer.writerow(
            [
                row.id,
                safe_cell(row.name),
                safe_cell(row.email),
                row.consented_at.isoformat(),
                json.dumps(row.history, ensure_ascii=False),
            ]
        )
        yield buffer.getvalue()


def analytics(campaign):
    days = list(
        campaign.leads.filter(reservation__in=CONFIRMED)
        .annotate(day=TruncDate("consented_at", tzinfo=UTC))
        .values("day")
        .annotate(count=Count("*"))
        .order_by("day")
    )
    total = sum(day["count"] for day in days)
    # Collapse text before grouping so private prose never enters the report.
    buckets = (
        Answer.objects.filter(lead__campaign=campaign, lead__reservation__in=CONFIRMED)
        .annotate(
            choice=Case(
                When(
                    definition__kind__in=["boolean", "single_choice", "multiple_choice"],
                    then=F("value"),
                ),
                output_field=JSONField(),
            )
        )
        .values("definition", "choice")
        .annotate(count=Count("*"))
        .order_by("definition")
    )
    summaries = []
    for bucket in buckets.iterator():
        definition = bucket["definition"]
        if not summaries or summaries[-1]["definition"] != definition:
            labels = ["true", "false"] if definition["kind"] == "boolean" else definition["options"]
            summaries.append(
                {"definition": definition, "answered": 0, "counts": dict.fromkeys(labels, 0)}
            )
        summary = summaries[-1]
        summary["answered"] += bucket["count"]
        choice = bucket["choice"]
        if choice is not None:
            for label in choice if isinstance(choice, list) else [choice]:
                summary["counts"][json.dumps(label) if isinstance(label, bool) else label] += (
                    bucket["count"]
                )
    return {
        "total": total,
        "days": days,
        "capacity": campaign.capacity,
        "utilization": total / campaign.capacity if campaign.capacity else None,
        "questions": summaries,
    }
