from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from modules.campaigns.models import Campaign, Status
from modules.questionnaires.models import TEXT
from modules.questionnaires.services import snapshot

from .models import Answer


def clean_value(question, value):
    kind = question["kind"]
    options = question["options"]
    if (
        kind in TEXT
        and isinstance(value, str)
        and value.strip()
        and len(value) <= question["max_length"]
        and "\x00" not in value
    ):
        value.encode("utf-8")
        return value.strip()
    if kind == "boolean" and type(value) is bool:
        return value
    if kind == "single_choice" and value in options:
        return value
    if (
        kind == "multiple_choice"
        and isinstance(value, list)
        and 0 < len(value) <= len(options)
        and all(item in options for item in value)
        and len(set(value)) == len(value)
    ):
        return value
    raise ValidationError("Invalid answer.")


def validated_answers(questions, answers):
    remaining = {a["question"]: a["value"] for a in answers}
    if len(remaining) != len(answers):
        raise ValidationError("Repeated question.")
    result = []
    for position, q in enumerate(questions):
        key = q["id"]
        if key in remaining:
            result.append(
                Answer(
                    question_id=key,
                    definition={**q, "position": position},
                    value=clean_value(q, remaining.pop(key)),
                )
            )
        elif q["required"]:
            raise ValidationError("Missing required answer.")
    if remaining:
        raise ValidationError("Unknown question.")
    return result


@transaction.atomic
def register(slug, public_key, *, name, email, revision, answers, consent, launch_opt_in=False):
    if consent is not True:
        raise ValidationError("Consent required.")
    campaign = get_object_or_404(
        Campaign.objects.select_for_update(),
        slug=slug.lower(),
        public_key=public_key,
        status=Status.ACTIVE,
    )
    current = snapshot(campaign.questions.all())
    if revision != current["revision"]:
        return "stale"
    rows = validated_answers(current["questions"], answers)
    if campaign.capacity is not None and campaign.leads.count() >= campaign.capacity:
        return "full"
    lead, created = campaign.leads.get_or_create(
        email=email, defaults={"name": name, "launch_opt_in": launch_opt_in, "consent_version": 2}
    )
    if created:
        for row in rows:
            row.lead = lead
        Answer.objects.bulk_create(rows)
        lead.delivery_set.create(kind="confirmation")
    return "accepted"
