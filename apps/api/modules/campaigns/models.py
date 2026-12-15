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


class Theme(models.TextChoices):
    INDIGO = "indigo"
    FOREST = "forest"
    SUNSET = "sunset"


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
    notify_at = models.DateTimeField(null=True, db_index=True)
    announced_at = models.DateTimeField(null=True)
    brand = models.CharField(max_length=60, default="Coming soon")
    headline = models.CharField(max_length=140, default="Something new is on the way")
    supporting_text = models.TextField(blank=True, max_length=1000)
    cta = models.CharField(
        max_length=40, default="Share this page", help_text="Label for the copy link button."
    )
    theme = models.CharField(max_length=12, choices=Theme, default=Theme.INDIGO)
    centered = models.BooleanField(default=True)
    show_countdown = models.BooleanField(default=False)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    public_key = models.UUIDField(null=True, editable=False)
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
            models.CheckConstraint(condition=models.Q(capacity__gt=0), name="positive_capacity"),
            models.CheckConstraint(
                condition=models.Q(public_key__isnull=True) | models.Q(status=Status.ACTIVE),
                name="only_active_public",
            ),
            models.CheckConstraint(
                condition=models.Q(theme__in=Theme.values), name="known_page_theme"
            ),
            models.CheckConstraint(
                condition=models.Q(brand__regex=r"\S", headline__regex=r"\S", cta__regex=r"\S"),
                name="page_copy_present",
            ),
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

    @property
    def public_path(self) -> str | None:
        return f"/p/{self.slug}/{self.public_key}" if self.public_key else None

    def publication_key(self, changes, publish):
        if changes.get("status", self.status) != Status.ACTIVE or publish is False:
            return None
        if (publish and not self.public_key) or (
            self.public_key and changes.get("slug", self.slug) != self.slug
        ):
            return uuid.uuid4()
        return self.public_key


class ManagedName(models.Model):
    """Retain issued names even after deletion so bookmarked links never change tenants."""

    hostname = models.CharField(max_length=253, primary_key=True)

    def __str__(self):
        return self.hostname


class CampaignDomain(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="domains")
    hostname = models.CharField(max_length=253)
    kind = models.CharField(max_length=8, choices=[("managed", "Managed"), ("custom", "Custom")])
    proof = models.UUIDField(default=uuid.uuid4)
    expires = models.DateTimeField(null=True)
    verified = models.BooleanField(default=False)
    check_at = models.DateTimeField(null=True, db_index=True)
    error = models.CharField(max_length=120, blank=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=["campaign", "kind"], name="one_domain_per_kind"),
            models.UniqueConstraint(
                fields=["hostname"], condition=models.Q(verified=True), name="one_verified_host"
            ),
            models.CheckConstraint(
                condition=models.Q(hostname=models.functions.Lower("hostname")),
                name="lowercase_domain",
            ),
            models.CheckConstraint(
                condition=models.Q(kind="managed", verified=True, expires=None)
                | models.Q(kind="custom", expires__isnull=False),
                name="valid_domain_lease",
            ),
        )

    def __str__(self):
        return self.hostname
