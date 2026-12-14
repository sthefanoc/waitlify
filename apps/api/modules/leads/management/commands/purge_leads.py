from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils.timezone import now

from modules.leads.models import Lead


class Command(BaseCommand):
    help = "Delete registrations and answers after 180 days."

    def handle(self, **options):
        Lead.objects.filter(consented_at__lte=now() - timedelta(days=180)).delete()
