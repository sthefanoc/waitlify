from datetime import timedelta

import stripe
from celery import shared_task
from django.db import transaction
from django.db.models import F
from django.utils.timezone import now

from modules.campaigns.models import Campaign
from modules.leads.models import Lead

from . import provider
from .models import Connection, Event, Payment


def outcome(payment, session):
    if session is None:
        return "failed"
    if (
        session["livemode"] is not False
        or session["mode"] != "payment"
        or session["client_reference_id"] != str(payment.pk)
        or session["amount_total"] != payment.amount
        or session["currency"] != payment.currency
        or (payment.session and payment.session != session["id"])
    ):
        raise provider.Unavailable
    if session["status"] == "expired" and session["payment_status"] == "unpaid":
        return "expired"
    intent = session["payment_intent"]
    if (
        session["status"] != "complete"
        or session["payment_status"] != "paid"
        or not isinstance(intent, dict)
    ):
        return "pending"
    charge = intent["latest_charge"]
    if (
        intent["status"] != "succeeded"
        or intent["amount_received"] != payment.amount
        or intent["currency"] != payment.currency
        or not charge["paid"]
        or (payment.intent and payment.intent != intent["id"])
    ):
        raise provider.Unavailable
    if charge["disputed"]:
        return "disputed"
    if charge["amount_refunded"]:
        return "refunded"
    return "paid"


@transaction.atomic
def apply(snapshot, session, state):
    # Serialize with capacity checks and campaign deletion. No network under these locks.
    Campaign.objects.select_for_update().filter(pk=snapshot.campaign_ref).first()
    payment = Payment.objects.select_for_update().filter(pk=snapshot.pk).first()
    if not payment or payment.revision != snapshot.revision:
        return
    if payment.state not in {"pending", "paid"}:
        return
    if payment.state != "pending" and state in {"pending", "expired", "failed"}:
        return
    if session:
        payment.return_path = ""
        payment.session = session["id"]
        intent = session["payment_intent"]
        if isinstance(intent, dict):
            payment.intent = intent["id"]
    payment.revision += 1
    payment.state = state
    payment.due = now() + timedelta(seconds=60) if state == "pending" else now() + timedelta(days=1)
    if state in {"expired", "failed", "refunded", "disputed"}:
        payment.return_path = ""
        payment.due = None
    payment.save()
    lead = Lead.objects.select_for_update().filter(pk=payment.lead_id).first()
    if not lead:
        return
    if state in {"expired", "failed"}:
        lead.delete()
    elif lead.reservation != state:
        lead.reservation = state
        if state == "paid":
            lead.paid_at = now()
            lead.delivery_set.get_or_create(kind="confirmation")
        lead.save(update_fields=["reservation", "paid_at"])


def refresh(payment):
    try:
        session = provider.checkout(payment)
        state = outcome(payment, session)
    except (stripe.StripeError, provider.Unavailable, KeyError, TypeError):
        Payment.objects.filter(pk=payment.pk, revision=payment.revision).update(
            due=now() + timedelta(minutes=2)
        )
        return None
    apply(payment, session, state)
    if payment.state != "pending":
        return None
    payment.refresh_from_db()
    if session and payment.state == "pending" and session["status"] == "open":
        return session.get("url")
    return None


@transaction.atomic
def receive(event):
    account = event.get("account")
    if not account or event.get("livemode") is not False:
        return
    if not Event.objects.get_or_create(pk=event["id"])[1]:
        return
    kind = event["type"]
    if kind in {"account.updated", "account.application.deauthorized"}:
        Connection.objects.filter(account=account).update(
            ready=False, checked=now() - timedelta(days=1)
        )
        return
    obj = event["data"]["object"]
    rows = Payment.objects.filter(account=account, state__in=["pending", "paid"])
    if kind.startswith("checkout.session."):
        rows = rows.filter(session=obj["id"])
    elif kind.startswith("charge.") and obj.get("payment_intent"):
        rows = rows.filter(intent=obj["payment_intent"])
    else:
        return
    rows.update(due=now(), revision=F("revision") + 1)


@shared_task(name="payments.reconcile")
def reconcile():
    Event.objects.filter(received__lt=now() - timedelta(days=30)).delete()
    Payment.objects.filter(created__lt=now() - timedelta(days=180)).exclude(
        state="pending"
    ).delete()
    for connection in Connection.objects.filter(checked__lt=now() - timedelta(hours=1))[:10]:
        provider.sync(connection)
    for payment in Payment.objects.filter(due__lte=now()).order_by("due")[:50]:
        # Lease a due row so overlapping beat ticks skip slow provider calls.
        if Payment.objects.filter(pk=payment.pk, revision=payment.revision, due__lte=now()).update(
            due=now() + timedelta(minutes=3)
        ):
            refresh(payment)
