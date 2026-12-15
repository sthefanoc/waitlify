from django.contrib.auth import get_user_model
from django.utils.timezone import now

from modules.campaigns.models import Campaign
from modules.leads.models import Lead

from .models import Subscription

PLANS = {"Free": {"active": 2, "leads": 500}, "Pro": {"active": 25, "leads": 25000}}


def plan(record):
    if record:
        if record.status in ("active", "trialing") and record.ends and record.ends > now():
            return "Pro"
        if record.status == "past_due" and record.grace and record.grace > now():
            return "Pro"
    return "Free"


def usage(owner, key):
    if key == "active":
        return Campaign.objects.filter(owner_id=owner, status="active").count()
    return Lead.objects.filter(campaign__owner_id=owner).count()


def available(owner, key):
    # Caller holds campaign lock through the write. Serialize across sibling campaigns.
    get_user_model().objects.select_for_update(no_key=True).get(pk=owner)
    record = Subscription.objects.select_for_update().filter(owner_id=owner).first()
    return usage(owner, key) < PLANS[plan(record)][key]
