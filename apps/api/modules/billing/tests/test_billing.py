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
import stripe
from django.db import connections
from kombu.exceptions import OperationalError
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.campaigns.models import Campaign

from .. import tasks
from ..models import Subscription
from ..policy import PLANS, plan

pytestmark = pytest.mark.django_db
path = "/api/billing/"


@pytest.fixture
def owner():
    return User.objects.create_user(email="creator@example.test")


@pytest.fixture
def api(settings, monkeypatch):
    settings.BILLING_PRICE_ID = "price_example"
    provider = MagicMock()
    monkeypatch.setattr(tasks, "client", lambda: provider)
    return provider


def test_sessions(owner, api):
    other = User.objects.create_user(email="second@example.test")
    a, b = APIClient(), APIClient()
    assert a.get(path).status_code == 403
    a.force_login(owner)
    b.force_login(other)
    locked = APIClient(enforce_csrf_checks=True)
    locked.force_login(owner)
    assert locked.post(path, {"action": "checkout"}, format="json").status_code == 403
    api.customers.create.return_value.id = "cus_a"
    api.prices.retrieve.return_value = MagicMock(
        livemode=False,
        currency="usd",
        unit_amount=1900,
        recurring=MagicMock(interval="month", interval_count=1, usage_type="licensed"),
    )
    sessions = api.checkout.sessions
    sessions.create.return_value = MagicMock(id="cs_a", url="https://checkout.stripe.com/test")
    sessions.retrieve.return_value = MagicMock(
        status="open", url="https://checkout.stripe.com/test"
    )
    for _ in range(2):
        assert a.post(path, {"action": "checkout"}, format="json").status_code == 200
    sessions.create.assert_called_once()
    assert sessions.create.call_args.args[0]["customer"] == "cus_a"
    assert not b.get(path).json()["portal"]
    assert b.post(path, {"action": "portal", "customer": "cus_a"}, format="json").status_code == 503
    portal = api.billing_portal.sessions.create
    portal.return_value.url = "https://billing.stripe.com/test"
    assert a.post(path, {"action": "portal", "customer": "cus_b"}, format="json").status_code == 200
    assert portal.call_args.args[0]["customer"] == "cus_a"


def test_recovery(owner, api):
    row = Subscription.objects.create(owner=owner, customer="cus_a")
    sub = MagicMock()
    subscriptions = api.subscriptions.list
    subscriptions.return_value.auto_paging_iter.return_value = [sub]
    end = int(time.time()) + 60
    item = {"price": {"id": "price_example"}, "current_period_end": end}
    state = {"customer": "cus_a", "livemode": False, "items": {"data": [item]}, "id": "sub_a"}
    sub.to_dict.side_effect = lambda: state
    for status in ["trialing", "active", "past_due", "past_due", "active", "unpaid", "canceled"]:
        state["status"] = status
        if status == "past_due":
            item["current_period_end"] = end + 2592000
        tasks.refresh(owner.pk)
        row.refresh_from_db()
        assert plan(row) == ("Free" if status in ("canceled", "unpaid") else "Pro")
        if status == "past_due":
            assert end + 259140 <= row.grace.timestamp() <= end + 259200
    assert not row.subscription
    subscriptions.side_effect = stripe.APIConnectionError("offline")
    assert APIClient().get(path).status_code == 403
    with pytest.raises(stripe.StripeError):
        tasks.refresh(owner.pk)


def test_signed(owner, settings, monkeypatch):
    secret = settings.BILLING_WEBHOOK_SECRET = secrets.token_hex()
    Subscription.objects.create(owner=owner, customer="cus_a")
    send = MagicMock()
    monkeypatch.setattr(tasks.update, "apply_async", send)
    event = {"id": "evt_a", "data": {"object": {"customer": "cus_a"}}, "livemode": False}

    def post(valid=True):
        raw = json.dumps(event)
        t = int(time.time())
        sig = hmac.new(secret.encode(), f"{t}.{raw}".encode(), hashlib.sha256).hexdigest()
        return (
            APIClient()
            .post(
                path + "webhook/",
                raw,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=f"t={t},v1={sig}" if valid else "",
            )
            .status_code
        )

    assert post(False) == 400
    send.side_effect = OperationalError()
    assert post() == 503
    send.reset_mock(side_effect=True)
    assert post() == post() == 204
    event["account"] = "acct_connect"
    assert post() == 400
    send.assert_called_once_with(args=[str(owner.pk)], retry=False)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("key", ["active", "leads"])
def test_last_place(key, owner, monkeypatch):
    monkeypatch.setitem(PLANS["Free"], key, 1)
    campaigns = [
        Campaign.objects.create(
            owner=owner,
            name="Test",
            slug=f"demo-{i}",
            public_key=uuid.uuid4() if key == "leads" else None,
            status="draft" if key == "active" else "active",
        )
        for i in range(2)
    ]
    barrier = Barrier(2)

    def run(c):
        try:
            client = APIClient()
            if key == "active":
                client.force_authenticate(owner)
                barrier.wait(timeout=10)
                return client.patch(
                    f"/api/campaigns/{c.pk}/", {"status": "active"}, format="json"
                ).status_code
            url = f"/api/public/campaigns/{c.slug}/{c.public_key}/"
            revision = client.get(url).json()["revision"]
            barrier.wait(timeout=10)
            return client.post(
                url + "registrations/",
                {
                    "name": "Example",
                    "email": "person@example.test",
                    "answers": [],
                    "revision": revision,
                    "consent": True,
                },
                format="json",
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(run, campaigns)) == ([200, 400] if key == "active" else [202, 409])


def test_checkout_timeout_and_price_mismatch(owner, api):
    api.customers.create.return_value.id = "cus_a"
    price = api.prices.retrieve.return_value
    price.livemode = False
    price.currency = "usd"
    price.unit_amount = 2000
    with pytest.raises(tasks.Unavailable):
        tasks.link(owner, "checkout")
    price.unit_amount = 1900
    price.recurring = MagicMock(interval="month", interval_count=1, usage_type="licensed")
    create = api.checkout.sessions.create
    create.side_effect = [stripe.APIConnectionError("offline"), MagicMock(id="cs_1", url="hosted")]
    with pytest.raises(stripe.APIConnectionError):
        tasks.link(owner, "checkout")
    assert tasks.link(owner, "checkout") == "hosted"
    assert create.call_args_list[0] == create.call_args_list[1]
    api.customers.create.assert_called_once()


def test_expiration_and_replay(owner, api):
    row = Subscription.objects.create(owner=owner, customer="cus_a")
    sub = MagicMock()
    api.subscriptions.list.return_value.auto_paging_iter.return_value = [sub]
    end = int(time.time()) + 1000
    sub.to_dict.return_value = {
        "id": "sub_a",
        "status": "active",
        "customer": "cus_a",
        "livemode": False,
        "cancel_at": end,
        "items": {"data": [{"price": {"id": "price_example"}, "current_period_end": end + 600}]},
    }
    tasks.update(str(owner.pk))
    row.refresh_from_db()
    assert row.cancel
    assert row.ends.timestamp() == end
    assert plan(row) == "Pro"
    sub.to_dict.return_value["items"]["data"][0]["price"]["id"] = "price_unknown"
    with pytest.raises(tasks.Unavailable):
        tasks.refresh(owner.pk)
    row.refresh_from_db()
    assert plan(row) == "Pro"
    row.ends = tasks.timestamp(end - 2000)
    assert plan(row) == "Free"
    sub.to_dict.return_value["status"] = "canceled"
    for _ in range(2):
        tasks.update(str(owner.pk))
        row.refresh_from_db()
        assert plan(row) == "Free"
