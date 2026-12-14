import uuid

from django.conf import settings
from django.db import models


class Status(models.TextChoices):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    ARCHIVED = "archived"


TRANSITIONS = {
    Status.DRAFT: (Status.ACTIVE, Status.ARCHIVED),
    Status.ACTIVE: (Status.PAUSED, Status.ARCHIVED),
    Status.PAUSED: (Status.ACTIVE, Status.ARCHIVED),
    Status.ARCHIVED: (Status.DRAFT,),
}
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class CampaignQuerySet(models.QuerySet):
    def for_owner(self, user):
        return self.filter(owner=user) if user.is_authenticated else self.none()


class Campaign(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="campaigns"
    )
    name = models.CharField(max_length=120)
    slug = models.CharField(max_length=80, unique=True)
    description = models.TextField(blank=True, max_length=3000)
    status = models.CharField(max_length=12, choices=Status, default=Status.DRAFT)
    launch_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CampaignQuerySet.as_manager()

    class Meta:
        ordering = (
            "-created_at",
            "-id",
        )
        indexes = (models.Index(fields=["owner", "-created_at", "-id"]),)
        constraints = (
            models.CheckConstraint(
                condition=models.Q(slug__regex=SLUG_PATTERN), name="campaign_slug_format"
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=Status.values), name="campaign_status_valid"
            ),
            models.CheckConstraint(
                condition=models.Q(name__regex=r"\S"), name="campaign_name_present"
            ),
        )

    def __str__(self):
        return self.name
