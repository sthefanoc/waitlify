import uuid
from datetime import UTC, datetime, timedelta

import stripe
from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils.timezone import now

from .models import Receipt, Subscription


class Unavailable(Exception):
    pass


def client():
    if not (
        settings.STRIPE_SECRET_KEY.startswith("sk_test_")
        and settings.BILLING_PRICE_ID.startswith("price_")
        and settings.BILLING_WEBHOOK_SECRET
    ):
        raise Unavailable
    return stripe.StripeClient(
        settings.STRIPE_SECRET_KEY,
        http_client=stripe.RequestsClient(timeout=6),
        max_network_retries=0,
    ).v1


def timestamp(value):
    return datetime.fromtimestamp(value, UTC)


def sync(row, api):
    # Called under the subscription lock. Re-read current platform state even for old events.
    result = api.subscriptions.list({"customer": row.customer, "status": "all", "limit": 100})
    current = []
    for sub in result.auto_paging_iter():
        data = sub.to_dict()
        if data["customer"] != row.customer or data["livemode"]:
            raise Unavailable
        if data["status"] not in ("canceled", "incomplete_expired"):
            current.append(data)
    if len(current) > 1:
        raise Unavailable
    if current:
        sub = current[0]
        items = sub["items"]["data"]
        if len(items) != 1 or items[0]["price"]["id"] != settings.BILLING_PRICE_ID:
            raise Unavailable
        item = items[0]
        end = timestamp(item["current_period_end"])
        row.cancel = bool(sub.get("cancel_at_period_end") or sub.get("cancel_at"))
        if sub.get("cancel_at"):
            end = min(end, timestamp(sub["cancel_at"]))
        if sub["status"] == "past_due":
            if row.subscription != sub["id"] or row.status not in ("active", "past_due"):
                row.grace = None
            elif row.status == "active":
                row.grace = min(end, row.ends + timedelta(days=3), now() + timedelta(days=3))
            elif row.grace:
                row.grace = min(end, row.grace)
        else:
            row.grace = None
        row.ends = end
        row.status = sub["status"]
        row.subscription = sub["id"]
    else:
        row.subscription = row.ends = row.grace = None
        row.cancel = False
        row.status = "free"
    row.save()


@transaction.atomic
def refresh(owner):
    row = Subscription.objects.select_for_update().get(pk=owner)
    sync(row, client())


@shared_task(name="billing.refresh", autoretry_for=(Unavailable,), retry_backoff=True)
def update(owner):
    try:
        refresh(owner)
    except Subscription.DoesNotExist:
        return
    except stripe.StripeError:
        raise Unavailable from None


@shared_task(name="billing.scan")
def scan():
    Receipt.objects.filter(received__lt=now() - timedelta(days=30)).delete()
    for owner in (
        Subscription.objects.exclude(customer=None).values_list("pk", flat=True).iterator()
    ):
        update.delay(str(owner))


def link(owner, action):
    Subscription.objects.get_or_create(owner=owner)
    api = client()
    ensure_customer(owner, action, api)
    return create_link(owner, action, api)


@transaction.atomic
def ensure_customer(owner, action, api):
    row = Subscription.objects.select_for_update().get(owner=owner)
    if not row.customer:
        if action == "portal":
            raise Unavailable
        row.customer = api.customers.create(
            {}, options={"idempotency_key": f"customer-{owner.pk}"}
        ).id
        row.save()


@transaction.atomic
def create_link(owner, action, api):
    row = Subscription.objects.select_for_update().get(owner=owner)
    base = settings.FRONTEND_URL.rstrip("/") + "/campaigns?billing=1"
    if action == "portal":
        return api.billing_portal.sessions.create(
            {"customer": row.customer, "return_url": base}
        ).url
    sync(row, api)
    if row.subscription:
        return None
    if row.session:
        old = api.checkout.sessions.retrieve(row.session)
        if old.status == "open":
            return old.url
        if old.status == "complete":
            sync(row, api)
            if row.subscription:
                return None
        row.attempt = uuid.uuid5(row.attempt, row.session)
    price = api.prices.retrieve(settings.BILLING_PRICE_ID)
    if (
        price.livemode
        or price.currency != "usd"
        or price.unit_amount != 1900
        or not price.recurring
        or price.recurring.interval != "month"
        or price.recurring.interval_count != 1
        or price.recurring.usage_type != "licensed"
    ):
        raise Unavailable
    session = api.checkout.sessions.create(
        {
            "customer": row.customer,
            "mode": "subscription",
            "line_items": [{"price": settings.BILLING_PRICE_ID, "quantity": 1}],
            "success_url": base,
            "cancel_url": base,
        },
        options={"idempotency_key": str(row.attempt)},
    )
    row.session = session.id
    row.save()
    return session.url
