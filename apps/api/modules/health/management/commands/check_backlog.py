import json
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils.timezone import now

from modules.campaigns.models import CampaignDomain
from modules.notifications.models import Delivery
from modules.payments.models import Payment


class Command(BaseCommand):
    help = "Alert on overdue work without exposing individual records."

    def handle(self, **options):
        cutoff = now() - timedelta(minutes=10)
        counts = {
            "domains": CampaignDomain.objects.filter(check_at__lt=cutoff).count(),
            "payments": Payment.objects.filter(due__lt=cutoff).count(),
            "mail": Delivery.objects.filter(
                state__in=["sending", "pending"], due__lt=cutoff
            ).count(),
        }
        self.stdout.write(json.dumps(counts))
        if any(counts.values()):
            raise CommandError("Background work overdue")
