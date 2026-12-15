import hashlib

from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from modules.campaigns.models import Campaign, Status
from modules.campaigns.routing import live
from modules.payments.models import Connection, Payment
from modules.payments.serializers import Quote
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
def register(
    slug,
    public_key,
    *,
    name,
    email,
    revision,
    answers,
    consent,
    launch_opt_in=False,
    price=None,
    token=None,
    domain_id=None,
):
    if consent is not True:
        raise ValidationError("Consent required.")
    campaign = get_object_or_404(
        Campaign.objects.select_for_update(),
        slug=slug.lower(),
        public_key=public_key,
        status=Status.ACTIVE,
    )
    if domain_id:
        mapping = get_object_or_404(
            campaign.domains.select_for_update(), pk=domain_id, verified=True
        )
        if not live(mapping):
            raise Http404
    current = snapshot(campaign.questions.all())
    if revision != current["revision"]:
        return "stale"
    rows = validated_answers(current["questions"], answers)
    actual = Quote(campaign.price).data if hasattr(campaign, "price") else None
    if price != actual or bool(price) != bool(token):
        return "stale"
    if price:
        connection = Connection.objects.filter(owner_id=campaign.owner_id, ready=True).first()
        if not connection:
            return "unavailable"
        digest = hashlib.sha256(token.encode()).hexdigest()
        existing = Payment.objects.filter(digest=digest).first()
        if existing:
            if (
                existing.campaign_ref == campaign.pk
                and existing.state == "pending"
                and existing.lead
                and existing.lead.email == email
            ):
                return existing
            return "unavailable"
        if campaign.leads.filter(email=email).exists():
            return "unavailable"
    if campaign.capacity is not None and campaign.leads.count() >= campaign.capacity:
        return "full"
    from modules.billing.policy import available

    if not available(campaign.owner_id, "leads"):
        return "full"
    lead, created = campaign.leads.get_or_create(
        email=email, defaults={"name": name, "launch_opt_in": launch_opt_in, "consent_version": 2}
    )
    if created:
        for row in rows:
            row.lead = lead
        Answer.objects.bulk_create(rows)
        if price:
            lead.reservation = "pending"
            lead.save(update_fields=["reservation"])
            try:
                return Payment.objects.create(
                    lead=lead,
                    campaign_ref=campaign.pk,
                    account=connection.account,
                    return_path=campaign.public_path,
                    digest=digest,
                    **actual,
                )
            except IntegrityError:
                # A concurrent submission can claim this token on a different campaign.
                transaction.set_rollback(True)
                return "unavailable"
        lead.delivery_set.create(kind="confirmation")
    return "accepted"
