import hashlib
import hmac
import json
import secrets
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import MagicMock

import pytest
from django.core.cache import cache
from django.db import connections
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.campaigns.models import Campaign
from modules.leads.reporting import analytics, export_rows
from modules.notifications.tasks import audience
from modules.payments import provider
from modules.payments.models import Connection, Event, Payment, Price
from modules.payments.tasks import apply, reconcile, refresh

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup(monkeypatch, settings):
    cache.clear()
    settings.STRIPE_WEBHOOK_SECRET = secrets.token_hex()
    owner = User.objects.create_user(email="owner@example.test")
    Connection.objects.create(owner=owner, account="acct_example", ready=True)
    campaign = Campaign.objects.create(
        owner=owner, name="Test", slug="test", status="active", capacity=1, public_key=uuid.uuid4()
    )
    Price.objects.create(campaign=campaign, amount=500, currency="usd")
    url = f"/api/public/campaigns/test/{campaign.public_key}/"
    page = APIClient().get(url).json()
    body = {
        "name": "Visitor",
        "email": "visitor@example.test",
        "consent": True,
        "answers": [],
        "launch_opt_in": True,
        "token": secrets.token_hex(),
        "revision": page["revision"],
        "price": page["price"],
    }
    client = MagicMock()
    monkeypatch.setattr(provider, "api", lambda: client)
    client.accounts.retrieve.return_value.to_dict.return_value = {
        "capabilities": {"card_payments": "active"}
    }

    def create(params, options):
        assert options["stripe_account"] == "acct_example"
        assert options["idempotency_key"] == params["client_reference_id"]
        assert params["line_items"][0]["price_data"]["unit_amount"] == 500
        assert params["success_url"].startswith(settings.FRONTEND_URL + "/p/test/")
        return MagicMock(to_dict=lambda: session(params["client_reference_id"], "open"))

    client.checkout.sessions.create.side_effect = create
    return campaign, url + "registrations/", body, client


def session(pk, status="complete", refund=0, disputed=False):
    return {
        "id": "cs_" + str(pk),
        "mode": "payment",
        "livemode": False,
        "client_reference_id": str(pk),
        "currency": "usd",
        "amount_total": 500,
        "status": status,
        "url": "https://checkout.stripe.com/test",
        "payment_status": "paid" if status == "complete" else "unpaid",
        "payment_intent": {
            "id": "pi_test",
            "currency": "usd",
            "status": "succeeded",
            "amount_received": 500,
            "latest_charge": {"paid": True, "amount_refunded": refund, "disputed": disputed},
        }
        if status == "complete"
        else None,
    }


def post(url, data):
    return APIClient().post(url, data, format="json")


def webhook(settings, kind, obj, account="acct_example", offset=0):
    raw = json.dumps(
        {"id": kind, "type": kind, "account": account, "livemode": False, "data": {"object": obj}}
    )
    stamp = int(time.time()) + offset
    signature = hmac.new(
        settings.STRIPE_WEBHOOK_SECRET.encode(), f"{stamp}.{raw}".encode(), hashlib.sha256
    ).hexdigest()
    return (
        APIClient()
        .post(
            "/api/stripe/webhook/",
            raw,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=f"t={stamp},v1={signature}",
        )
        .status_code
    )


@pytest.mark.parametrize(
    ("currency", "amount"),
    [("usd", 49), ("eur", True), ("jpy", 99), ("gbp", 500), ("usd", 500.0), ("usd", 1000000)],
)
def test_settings(setup, currency, amount):
    c, _, _, client = setup
    url = f"/api/campaigns/{c.pk}/payments/"
    actor = APIClient()
    actor.force_login(User.objects.create_user(email="second@example.test"))
    assert actor.get(url).status_code == 404
    assert actor.post(url).status_code == 404
    assert actor.put(url, {"price": None}, format="json").status_code == 404
    actor.force_login(c.owner)
    assert actor.get(url).json()["connection"] == "ready"
    assert (
        actor.put(
            url, {"price": {"currency": currency, "amount": amount}}, format="json"
        ).status_code
        == 400
    )
    data = {"price": {"currency": "jpy", "amount": 100}}
    assert actor.put(url, data, format="json").status_code == 204
    client.accounts.retrieve.return_value.charges_enabled = False
    assert actor.put(url, data, format="json").status_code == 409
    assert actor.put(url, {"price": None}, format="json").status_code == 204


@pytest.mark.parametrize(
    ("refund", "disputed", "state"), [(50, False, "refunded"), (0, True, "disputed")]
)
def test_lifecycle(setup, settings, refund, disputed, state):
    c, url, data, client = setup
    assert post(url, {**data, "price": {"currency": "usd", "amount": 51}}).status_code == 409
    assert post(url, data).status_code == 201
    assert post(url, data).status_code == 201
    assert post(url, {**data, "token": secrets.token_hex()}).status_code == 409
    payment = Payment.objects.get()
    lead = c.leads.get()
    assert not lead.delivery_set.exists()
    assert not audience(c).exists()
    assert analytics(c)["total"] == 0
    assert len(list(export_rows(c.leads.all()))) == 1
    assert post("/api/public/payment/", {"token": secrets.token_hex()}).status_code == 404
    kind = "checkout.session.completed"
    obj = {"id": payment.session}
    assert webhook(settings, kind, obj, offset=-600) == 400
    assert post("/api/stripe/webhook/", {}).status_code == 400
    assert webhook(settings, kind, obj) == 204
    assert webhook(settings, kind, obj) == 204
    assert Event.objects.count() == 1
    assert not lead.delivery_set.exists()
    result = client.checkout.sessions.retrieve.return_value
    result.to_dict.return_value = session(payment.pk)
    reconcile()
    assert post("/api/public/payment/", {"token": data["token"]}).json()["state"] == "paid"
    assert audience(c).count() == analytics(c)["total"] == lead.delivery_set.count() == 1
    stale = Payment.objects.get()
    assert webhook(settings, "charge.refunded", {"payment_intent": "pi_test"}) == 204
    result.to_dict.return_value = session(payment.pk, refund=refund, disputed=disputed)
    reconcile()
    apply(stale, session(payment.pk), "paid")
    assert webhook(settings, "checkout.session.expired", obj) == 204
    reconcile()
    assert Payment.objects.get().state == state
    assert not audience(c).exists()
    assert analytics(c)["total"] == 0
    assert lead.delivery_set.count() == 1


def test_outage_and_retry(setup, settings):
    c, url, data, client = setup
    sessions = client.checkout.sessions
    create = sessions.create.side_effect
    sessions.create.side_effect = provider.Unavailable
    assert post(url, data).json() == {"url": None}
    sessions.create.side_effect = create
    assert post("/api/public/payment/", {"token": data["token"], "resume": True}).json()["url"]
    payment = Payment.objects.get()
    sessions.retrieve.return_value.to_dict.return_value = {
        **session(payment.pk),
        "amount_total": 400,
    }
    refresh(payment)
    assert payment.state == "pending"
    sessions.retrieve.return_value.to_dict.return_value = session(payment.pk, "expired")
    refresh(payment)
    assert not c.leads.exists()
    assert post(url, {**data, "token": secrets.token_hex()}).status_code == 201
    assert Payment.objects.count() == 2
    assert webhook(settings, "account.application.deauthorized", {}) == 204
    assert not Connection.objects.get().ready


@pytest.mark.django_db(transaction=True)
def test_capacity(setup):
    c, url, data, _ = setup
    barrier = Barrier(2)

    def register(i):
        try:
            barrier.wait(timeout=5)
            return post(
                url, {**data, "email": f"a{i}@example.test", "token": secrets.token_hex()}
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(register, range(2))) == [201, 409]
    assert c.leads.count() == Payment.objects.count() == 1


def test_disconnect_wins_during_sync(setup, settings):
    _, _, _, client = setup
    connection = Connection.objects.get()

    def disconnect(account):
        assert webhook(settings, "account.application.deauthorized", {}, account) == 204
        return client.accounts.retrieve.return_value

    client.accounts.retrieve.side_effect = disconnect
    assert not provider.sync(connection)
    assert not Connection.objects.get().ready


def test_onboarding_and_csrf(setup, settings):
    c, _, _, client = setup
    url = f"/api/campaigns/{c.pk}/payments/"
    actor = APIClient(enforce_csrf_checks=True)
    actor.force_login(c.owner)
    assert actor.post(url).status_code == 403
    assert actor.put(url, {"price": None}, format="json").status_code == 403
    actor = APIClient()
    actor.force_login(c.owner)
    Connection.objects.all().delete()
    client.accounts.create.return_value.id = "acct_demo"
    client.account_links.create.return_value.url = "https://connect.stripe.com/demo"
    for _ in range(2):
        result = actor.post(url, HTTP_HOST="testserver")
        assert result.status_code == 200
        assert "no-store" in result["Cache-Control"]
    client.accounts.create.assert_called_once()
    assert (
        client.account_links.create.call_args.args[0]["return_url"]
        == settings.FRONTEND_URL.rstrip("/") + "/"
    )
    assert Connection.objects.get(owner=c.owner).account == "acct_demo"


@pytest.mark.parametrize("found", [True, False])
def test_lost_session_recovery(setup, found):
    from datetime import timedelta

    from django.utils.timezone import now

    c, url, data, client = setup
    sessions = client.checkout.sessions
    sessions.create.side_effect = provider.Unavailable
    assert post(url, data).status_code == 201
    Payment.objects.update(created=now() - timedelta(hours=4))
    payment = Payment.objects.get()
    result = MagicMock(client_reference_id=str(payment.pk))
    result.to_dict.return_value = session(payment.pk)
    sessions.list.return_value.auto_paging_iter.return_value = [result] if found else []
    refresh(payment)
    sessions.create.assert_called_once()
    assert payment.state == ("paid" if found else "failed")
    assert c.leads.exists() == found
    if found:
        c.delete()
        assert Payment.objects.get().lead_id is None
    Payment.objects.update(created=now() - timedelta(days=181))
    reconcile()
    assert not Payment.objects.exists()


def test_wrong_account_and_pending_delete(setup, settings):
    c, url, data, _ = setup
    assert post(url, data).status_code == 201
    actor = APIClient()
    actor.force_login(c.owner)
    assert actor.delete(f"/api/campaigns/{c.pk}/").status_code == 400
    row = Payment.objects.get()
    assert webhook(settings, "checkout.session.completed", {"id": row.session}, "acct_other") == 204
    assert Payment.objects.get().revision == row.revision


def test_live_key_refused(settings):
    settings.STRIPE_SECRET_KEY = "sk_" + "live_" + secrets.token_hex()
    settings.STRIPE_WEBHOOK_SECRET = secrets.token_hex()
    with pytest.raises(provider.Unavailable):
        provider.api()
