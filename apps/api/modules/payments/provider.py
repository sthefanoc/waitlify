from datetime import timedelta

import stripe
from django.conf import settings
from django.utils.timezone import now

from .models import Connection


class Unavailable(Exception):
    pass


def api():
    key = settings.STRIPE_SECRET_KEY
    if not key.startswith("sk_test_") or not settings.STRIPE_WEBHOOK_SECRET:
        raise Unavailable
    return stripe.StripeClient(key, http_client=stripe.RequestsClient(timeout=8)).v1


def sync(connection):
    previous = connection.checked
    try:
        account = api().accounts.retrieve(connection.account)
    except (Unavailable, stripe.StripeError):
        connection.ready = False
    else:
        connection.ready = bool(
            account.charges_enabled
            and account.payouts_enabled
            and account.to_dict().get("capabilities", {}).get("card_payments") == "active"
        )
    connection.checked = now()
    # A deauthorization received during this request takes precedence.
    if not Connection.objects.filter(pk=connection.pk, checked=previous).update(
        ready=connection.ready, checked=connection.checked
    ):
        return False
    return connection.ready


def onboard(owner, connection):

    client = api()
    if not connection:
        account = client.accounts.create(
            {
                "controller": {
                    "stripe_dashboard": {"type": "full"},
                    "fees": {"payer": "account"},
                    "losses": {"payments": "stripe"},
                    "requirement_collection": "stripe",
                },
                "capabilities": {
                    "card_payments": {"requested": True},
                    "transfers": {"requested": True},
                },
            },
            options={"idempotency_key": f"connect-{owner.pk}"},
        )
        connection, _ = Connection.objects.get_or_create(
            owner=owner, defaults={"account": account.id}
        )
    url = settings.FRONTEND_URL.rstrip("/") + "/"
    return client.account_links.create(
        {
            "account": connection.account,
            "type": "account_onboarding",
            "refresh_url": url,
            "return_url": url,
        }
    ).url


def checkout(payment):
    client = api().checkout.sessions
    options = {"stripe_account": payment.account}
    if payment.session:
        return client.retrieve(
            payment.session, {"expand": ["payment_intent.latest_charge"]}, options=options
        ).to_dict()
    # A lost response must never produce another session after idempotency keys expire.
    if now() - payment.created >= timedelta(hours=2):
        # Allow any in-flight create request to settle before concluding absence.
        if now() - payment.created < timedelta(hours=2, minutes=2):
            raise Unavailable
        sessions = client.list(
            {
                "created": {
                    "gte": int(payment.created.timestamp()) - 60,
                    "lte": int((payment.created + timedelta(hours=2, minutes=2)).timestamp()),
                }
            },
            options=options,
        )
        for session in sessions.auto_paging_iter():
            if session.client_reference_id == str(payment.pk):
                return session.to_dict()
        return None

    connection = Connection.objects.filter(account=payment.account).first()
    if not connection or not sync(connection):
        raise Unavailable
    url = settings.FRONTEND_URL.rstrip("/") + payment.return_path
    return client.create(
        {
            "client_reference_id": str(payment.pk),
            "mode": "payment",
            "payment_method_types": ["card"],
            "expires_at": int((payment.created + timedelta(hours=3)).timestamp()),
            "line_items": [
                {
                    "price_data": {
                        "currency": payment.currency,
                        "unit_amount": payment.amount,
                        "product_data": {"name": "Waitlist reservation"},
                    },
                    "quantity": 1,
                }
            ],
            "success_url": url + "?checkout=return",
            "cancel_url": url + "?checkout=cancel",
        },
        options={**options, "idempotency_key": str(payment.pk)},
    ).to_dict()
