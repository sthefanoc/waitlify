import uuid

from django.db import models
from django.db.models.fields.json import KT
from django.db.models.functions import Cast, Lower, Trim

CONFIRMED = ("free", "paid")


class Lead(models.Model):
    reservation = models.CharField(max_length=20, default="free")
    paid_at = models.DateTimeField(null=True)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(
        "campaigns.Campaign", on_delete=models.CASCADE, related_name="leads"
    )
    name = models.CharField(max_length=120)
    email = models.EmailField()
    consented_at = models.DateTimeField(auto_now_add=True)
    consent_version = models.PositiveSmallIntegerField(default=1)
    launch_opt_in = models.BooleanField(default=False)
    unsubscribed_at = models.DateTimeField(null=True)

    class Meta:
        indexes = (
            models.Index(fields=["consented_at"]),
            models.Index(fields=["campaign", "consented_at", "id"], name="lead_campaign_time"),
        )
        constraints = (
            models.UniqueConstraint(fields=["campaign", "email"], name="campaign_email"),
            models.CheckConstraint(
                condition=models.Q(email=Lower(Trim("email")), name__regex=r"\S")
                & ~models.Q(email=""),
                name="canonical_lead",
            ),
        )

    def __str__(self):
        return str(self.pk)


class Answer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="answers")
    # Historical identity, deliberately independent of live question deletion.
    question_id = models.UUIDField()
    definition = models.JSONField()
    value = models.JSONField()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=["lead", "question_id"], name="one_answer"),
            models.CheckConstraint(
                condition=models.Q(
                    definition__has_key="id",
                    question_id=Cast(KT("definition__id"), models.UUIDField()),
                ),
                name="snapshot_identity",
            ),
        )

    def __str__(self):
        return str(self.pk)
