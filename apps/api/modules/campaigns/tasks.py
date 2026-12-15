from datetime import timedelta

import dns.resolver
from celery import shared_task
from django.db import IntegrityError, transaction
from django.utils.timezone import now

from .domains import entitled, zone
from .models import CampaignDomain

UNAVAILABLE = "Resolver unavailable. Retry later."


def inspect_dns(row):
    try:
        records = dns.resolver.resolve(
            "_waitlify." + row.hostname + ".", "TXT", lifetime=4, search=False
        )
        if [b"".join(record.strings) for record in records] != [str(row.proof).encode()]:
            return "Keep only the current TXT value."
        targets = dns.resolver.resolve(row.hostname + ".", "CNAME", lifetime=4, search=False)
        if str(targets[0].target).lower() != "edge." + zone() + ".":
            return "Check the CNAME target."
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
        return "Missing DNS record. Check both entries."
    except dns.exception.DNSException:
        return UNAVAILABLE
    return ""


@shared_task(name="domains.verify")
def verify(pk):
    row = CampaignDomain.objects.filter(pk=pk, kind="custom", check_at__isnull=False).first()
    if not row:
        return
    current = CampaignDomain.objects.filter(pk=pk, proof=row.proof, check_at=row.check_at)
    if row.expires <= now():
        current.update(verified=False, check_at=None, error="Expired. Retry with a new TXT value.")
        return
    if not entitled(row.campaign.owner_id):
        current.update(verified=False, check_at=None, error="Upgrade and retry verification.")
        return
    error = inspect_dns(row)
    # Compare the challenge and schedule after network I/O. Discard late results.
    current = current.filter(expires__gt=now())
    if not error:
        try:
            with transaction.atomic():
                current.update(
                    verified=True,
                    error="",
                    expires=now() + timedelta(hours=2),
                    check_at=now() + timedelta(minutes=30),
                )
            return
        except IntegrityError:
            error = "Host still assigned. Retry after the previous lease ends."
    if row.verified and error != UNAVAILABLE:
        current.update(
            verified=False,
            expires=now(),
            check_at=None,
            error="DNS proof lost. Retry and publish a fresh TXT value.",
        )
    else:
        current.update(verified=False, error=error, check_at=now() + timedelta(minutes=10))


@shared_task(name="domains.scan")
def scan():
    for pk in (
        CampaignDomain.objects.filter(check_at__lte=now()).values_list("pk", flat=True).iterator()
    ):
        verify.delay(str(pk))
