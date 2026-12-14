import uuid

from django.db import models

TEXT = {"short_text": 200, "long_text": 2000}
CHOICES = ("single_choice", "multiple_choice")
KINDS = (*TEXT, *CHOICES, "boolean")
LIMIT = 25


class Question(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(
        "campaigns.Campaign", related_name="questions", on_delete=models.CASCADE
    )
    position = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=20, choices=[(k, k) for k in KINDS])
    label = models.CharField(max_length=120)
    description = models.CharField(max_length=500, blank=True)
    required = models.BooleanField(default=False)
    options = models.JSONField(default=list)
    max_length = models.PositiveSmallIntegerField(null=True)

    class Meta:
        ordering = ("position",)
        constraints = (
            models.UniqueConstraint(
                fields=["campaign", "position"],
                name="question_order",
                deferrable=models.Deferrable.DEFERRED,
            ),
            models.CheckConstraint(
                condition=models.Q(position__lt=LIMIT) & ~models.Q(label=""), name="question_bounds"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(kind__in=[*CHOICES, "boolean"], max_length__isnull=True)
                    | (
                        models.Q(max_length__isnull=False, max_length__gte=1, options=[])
                        & (
                            models.Q(kind="short_text", max_length__lte=200)
                            | models.Q(kind="long_text", max_length__lte=2000)
                        )
                    )
                )
                & (~models.Q(kind="boolean") | models.Q(options=[])),
                name="question_kind_rules",
            ),
        )

    def __str__(self):
        return self.label
