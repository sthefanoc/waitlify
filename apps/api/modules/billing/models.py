import uuid

from django.conf import settings
from django.db import models


class Subscription(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True
    )
    customer = models.CharField(max_length=255, null=True, unique=True)  # noqa: DJ001 - unique nullable identifier
    subscription = models.CharField(max_length=255, null=True, unique=True)  # noqa: DJ001 - unique nullable identifier
    status = models.CharField(max_length=40, default="free")
    ends = models.DateTimeField(null=True)
    cancel = models.BooleanField(default=False)
    grace = models.DateTimeField(null=True)
    attempt = models.UUIDField(default=uuid.uuid4)
    session = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.status


class Receipt(models.Model):
    event = models.CharField(max_length=255, primary_key=True)
    received = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return "Billing receipt"
