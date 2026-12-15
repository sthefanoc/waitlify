import uuid
from datetime import timedelta
from unittest.mock import Mock

import pytest
from django.db import transaction
from django.utils.timezone import now
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.campaigns.models import Campaign
from modules.leads.models import Lead
from modules.notifications import tasks
from modules.notifications.models import Delivery

pytestmark = pytest.mark.django_db


@pytest.fixture
def campaign():
    return Campaign.objects.create(
        owner=User.objects.create_user(email="demo@example.test"),
        slug="demo",
        brand="Demo & Co",
        name="Private",
        public_key=uuid.uuid4(),
        status="active",
    )


def join(campaign, opt=True):
    path = f"/api/public/campaigns/demo/{campaign.public_key}/"
    client = APIClient()
    revision = client.get(path).json()["revision"]
    return client.post(
        path + "registrations/",
        {
            "name": "Test",
            "email": "visitor@example.test",
            "answers": [],
            "revision": revision,
            "consent": True,
            "launch_opt_in": opt,
        },
        format="json",
    )


def test_rollback_duplicate_and_suppression(campaign, mailoutbox):
    with transaction.atomic():
        assert join(campaign).status_code == 202
        assert not mailoutbox
        transaction.set_rollback(True)
    assert not Delivery.objects.exists()
    assert join(campaign, "false").status_code == 400
    assert join(campaign).status_code == 202
    tasks.drain()
    assert len(mailoutbox) == 1
    assert "Demo &amp; Co" in mailoutbox[0].alternatives[0].content
    token = mailoutbox[0].body.split("unsubscribe#")[1].split()[0]
    campaign.notify_at = now()
    campaign.save()
    assert tasks.expand()
    client = APIClient()
    for value, status in [(token + "x", 400), (token, 204), (token, 204)]:
        assert (
            client.post("/api/public/unsubscribe/", {"token": value}, format="json").status_code
            == status
        )
    assert join(campaign).status_code == 202
    tasks.drain()
    assert Delivery.objects.get(kind="launch").state == "skipped"
    assert len(mailoutbox) == 1


def test_owner_schedule(campaign, mailoutbox):
    join(campaign)
    campaign.leads.create(name="Legacy", email="old@example.test", launch_opt_in=True)
    client = APIClient()
    path = f"/api/campaigns/{campaign.pk}/email/"

    def schedule(when):
        return client.put(path, {"notify_at": when}, format="json")

    assert schedule(None).status_code == 403
    client.force_authenticate(User.objects.create_user(email="other@example.test"))
    assert schedule(None).status_code == 404
    assert client.get(path).status_code == 404
    client.force_authenticate(campaign.owner)
    assert schedule(now()).status_code == 409
    for days in [2, 1]:
        assert schedule(now() + timedelta(days=days)).json()["eligible"] == 1
        assert not tasks.expand()
    assert schedule(None).json()["notify_at"] is None
    Campaign.objects.update(notify_at=now())
    tasks.drain()
    tasks.drain()
    assert len(mailoutbox) == 2
    assert schedule(None).status_code == 409
    assert len(client.get(path).json()["deliveries"]) == 2


@pytest.mark.parametrize("reason", ["delete", "expire", "unpublish", "consent"])
def test_recheck(campaign, reason, mailoutbox):
    join(campaign)
    Campaign.objects.update(notify_at=now())
    assert tasks.expand()
    if reason == "delete":
        campaign.leads.all().delete()
    elif reason == "expire":
        campaign.leads.update(consented_at=now() - timedelta(days=180))
    elif reason == "unpublish":
        Campaign.objects.update(public_key=None)
    else:
        campaign.leads.update(consent_version=1)
    tasks.drain()
    assert not mailoutbox
    tasks.purge()
    if reason in {"delete", "expire"}:
        assert not Delivery.objects.exists()
        assert not Lead.objects.exists()


def test_retries(campaign, monkeypatch, mailoutbox):
    join(campaign, False)
    connection = Mock()
    connection.open.side_effect = ConnectionRefusedError
    with monkeypatch.context() as patch:
        patch.setattr(tasks, "get_connection", lambda: connection)
        for seconds in [30, 60, 120]:
            start = now()
            tasks.drain()
            job = Delivery.objects.get()
            assert job.due >= start + timedelta(seconds=seconds)
            assert job.state == "pending"
            Delivery.objects.update(due=now())
    tasks.drain()
    assert len(mailoutbox) == 1
    assert "unsubscribe" not in mailoutbox[0].body
    assert Delivery.objects.get().attempts == 4


def test_interrupted_claim(campaign, mailoutbox):
    join(campaign)
    pk = tasks.claim()
    assert tasks.claim() is None
    Delivery.objects.update(due=now())
    tasks.drain()
    tasks.deliver(pk)
    assert Delivery.objects.get().state == "unknown"
    assert not mailoutbox


def test_exhaustion(campaign, monkeypatch, mailoutbox):
    join(campaign)
    monkeypatch.setattr(tasks, "submit", lambda message: "pending")
    for _ in range(5):
        Delivery.objects.update(due=now())
        tasks.drain()
    job = Delivery.objects.get()
    assert (job.attempts, job.state) == (4, "failed")
    assert not mailoutbox


def test_stale_reset(campaign, mailoutbox):
    from modules.accounts.services import request_password_reset

    owner = campaign.owner
    owner.set_password(uuid.uuid4().hex)
    owner.save()
    request_password_reset(email=owner.email)
    owner.set_password(uuid.uuid4().hex)
    owner.save()
    tasks.drain()
    assert Delivery.objects.get().state == "skipped"
    assert not mailoutbox


def test_unpublish_cancels(campaign):
    client = APIClient()
    client.force_authenticate(campaign.owner)
    path = f"/api/campaigns/{campaign.pk}/"
    Campaign.objects.update(notify_at=now() + timedelta(days=1))
    assert client.patch(path, {"publish": False}, format="json").status_code == 200
    assert client.get(path + "email/").json()["notify_at"] is None
