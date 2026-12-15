import uuid

from django.conf import settings
from django.db import models
from django.utils.timezone import now


class Delivery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lead = models.ForeignKey("leads.Lead", null=True, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE)
    kind = models.CharField(max_length=12)
    state = models.CharField(max_length=12, default="pending")
    created = models.DateTimeField(auto_now_add=True)
    due = models.DateTimeField(default=now)
    attempts = models.PositiveSmallIntegerField(default=0)
    fingerprint = models.CharField(max_length=64, blank=True)

    class Meta:
        indexes = (models.Index(fields=["state", "due"]),)
        constraints = (
            models.UniqueConstraint(fields=["lead", "kind"], name="one_lead_message"),
            models.CheckConstraint(
                name="delivery_target",
                condition=(
                    models.Q(kind="reset", user__isnull=False, lead__isnull=True)
                    | models.Q(
                        kind__in=["confirmation", "launch"], user__isnull=True, lead__isnull=False
                    )
                ),
            ),
        )

    def __str__(self):
        return str(self.pk)
