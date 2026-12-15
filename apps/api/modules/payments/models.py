import uuid

from django.conf import settings
from django.db import models
from django.utils.timezone import now


class Connection(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    account = models.CharField(max_length=128, unique=True)
    ready = models.BooleanField(default=False)
    checked = models.DateTimeField(default=now)

    def __str__(self):
        return str(self.pk)


class Money(models.Model):
    amount = models.PositiveIntegerField()
    currency = models.CharField(max_length=3)

    class Meta:
        abstract = True
        constraints = (
            models.CheckConstraint(
                name="%(class)s_price",
                condition=(
                    models.Q(currency__in=["usd", "eur"], amount__gte=50)
                    | models.Q(currency="jpy", amount__gte=100)
                )
                & models.Q(amount__lte=999999),
            ),
        )

    def __str__(self):
        return str(self.pk)


class Price(Money):
    campaign = models.OneToOneField("campaigns.Campaign", on_delete=models.CASCADE)


class Payment(Money):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    lead = models.ForeignKey("leads.Lead", null=True, on_delete=models.SET_NULL)
    campaign_ref = models.UUIDField()
    account = models.CharField(max_length=128)
    digest = models.CharField(max_length=64, unique=True)
    return_path = models.CharField(max_length=160)
    session = models.CharField(max_length=256, blank=True, null=True, unique=True)
    intent = models.CharField(max_length=256, blank=True, null=True, unique=True)
    state = models.CharField(max_length=20, default="pending")
    created = models.DateTimeField(default=now)
    due = models.DateTimeField(default=now, db_index=True, null=True)
    revision = models.PositiveIntegerField(default=0)


class Event(models.Model):
    id = models.CharField(max_length=256, primary_key=True)
    received = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.pk
