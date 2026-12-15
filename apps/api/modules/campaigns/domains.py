import re
import uuid
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.timezone import now
from rest_framework.exceptions import ValidationError

from modules.billing.models import Subscription
from modules.billing.policy import plan

LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
RESERVED = {
    "admin",
    "api",
    "app",
    "auth",
    "billing",
    "cdn",
    "dashboard",
    "edge",
    "mail",
    "ns1",
    "ns2",
    "static",
    "support",
    "www",
    "staging",
    "status",
    "assets",
    "login",
}


def valid(host):
    return len(host) <= 253 and all(
        LABEL.fullmatch(part) and not part.startswith("xn--") for part in host.split(".")
    )


def zone():
    value = settings.CAMPAIGN_ZONE
    if (
        not valid(value)
        or "." not in value
        or any("*" in h or h.startswith(".") for h in settings.ALLOWED_HOSTS)
    ):
        raise ImproperlyConfigured("Use a dedicated campaign zone and exact application hosts.")
    return value


def normalize(value, kind):
    value = value.strip()
    if value.endswith("."):
        value = value[:-1]
    if not value.isascii():
        raise ValidationError({"hostname": "Use ASCII letters, numbers and hyphens."})
    value = value.lower()
    if kind == "managed":
        if (
            "." in value
            or value in RESERVED
            or not valid(value)
            or len(value) + 1 + len(zone()) > 253
        ):
            raise ValidationError(
                {"hostname": "Choose another non-reserved label (1-63 characters)."}
            )
        return value + "." + zone()
    protected = [zone(), urlsplit(settings.FRONTEND_URL).hostname, *settings.ALLOWED_HOSTS]
    if (
        not valid(value)
        or len(value) > 243
        or value.count(".") < 2
        or not re.fullmatch("[a-z]{2,63}", value.split(".")[-1])
        or any(
            value == h or value.endswith("." + h) or h.endswith("." + value) for h in protected if h
        )
        or value.split(".")[-1] in {"internal", "local", "localhost", "invalid", "onion"}
    ):
        raise ValidationError({"hostname": "Use a separate public hostname like join.example.com."})
    return value


def entitled(owner):
    return plan(Subscription.objects.filter(owner_id=owner).first()) == "Pro"


def state(row, pro):
    if row.kind == "managed":
        return "active" if row.hostname.endswith("." + zone()) else "suspended"
    if not pro:
        return "suspended"
    if row.expires <= now():
        return "expired"
    return "active" if row.verified else "pending"


def challenge(row):
    row.proof = uuid.uuid4()
    row.verified = False
    row.expires = now() + timedelta(days=1)
    row.error = ""
    row.check_at = now()
    row.save()
