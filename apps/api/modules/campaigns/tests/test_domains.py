import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from types import SimpleNamespace

import dns.resolver
import pytest
from django.db import connections
from django.utils.timezone import now
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.billing.models import Subscription
from modules.billing.policy import PLANS
from modules.campaigns import tasks
from modules.campaigns.domains import normalize
from modules.campaigns.models import Campaign, CampaignDomain

pytestmark = pytest.mark.django_db
host = "join.example.test"


def account(slug, owner=None):
    user = owner or User.objects.create_user(email=slug + "@example.test")
    campaign = Campaign.objects.create(
        owner=user, name=slug, slug=slug, status="active", public_key=uuid.uuid4()
    )
    client = APIClient()
    client.force_login(user)
    return SimpleNamespace(
        client=client,
        owner=user,
        campaign=campaign,
        path=f"/api/campaigns/{campaign.pk}/domains/",
        page=f"/api/public/campaigns/{slug}/{campaign.public_key}/",
    )


def change(a, action, **data):
    return a.client.post(a.path, {"action": action, **data}, format="json")


def pro(a):
    return Subscription.objects.create(
        owner=a.owner, status="active", ends=now() + timedelta(days=2)
    )


@pytest.mark.parametrize(
    "value", ["admin", "WWW.", "-abc", "a-", "a.b", "a/b", "x:80", "é", "xn--test", "a" * 64]
)
def test_label(value):
    with pytest.raises(ValidationError):
        normalize(value, "managed")


@pytest.mark.parametrize(
    "value",
    [
        "example.com",
        "foo.pages.localhost",
        "foo.localhost",
        "a..test",
        "127.0.0.1",
        "a.b.com:8000",
        "*.example.org",
        "foo.testserver.com/",
    ],
)
def test_host(value):
    with pytest.raises(ValidationError):
        normalize(value, "custom")


def test_managed(settings, tmp_path):
    settings.CAMPAIGN_BUILD = tmp_path
    (tmp_path / "index.html").write_text("<head></head>")
    a, b = account("alpha"), account("beta")
    assert b.client.get(a.path).status_code == 404
    assert b.client.post(a.path, {"action": "managed", "hostname": "foo"}).status_code == 404
    csrf = APIClient(enforce_csrf_checks=True)
    csrf.force_login(a.owner)
    assert csrf.post(a.path, {"action": "managed", "hostname": "foo"}).status_code == 403
    item = change(a, "managed", hostname="Foo.").json()["items"][0]
    assert item["hostname"] == "foo.pages.localhost"
    assert change(b, "remove", id=item["id"]).status_code == 404
    visitor = APIClient(HTTP_HOST="FOO.pages.localhost:8001")
    assert a.campaign.public_path.encode() in visitor.get("/").content
    for url in [b.page, a.path, "/api/auth/csrf/", "/admin/", "/api/public/payment/"]:
        assert visitor.get(url).status_code == 404
    page = visitor.get(a.page)
    assert not page.cookies
    assert "no-store" in page["Cache-Control"]
    data = {
        "revision": page.json()["revision"],
        "name": "Example",
        "email": "lead@example.test",
        "consent": True,
        "answers": [],
    }
    for _ in range(2):
        assert visitor.post(a.page + "registrations/", data, format="json").status_code == 202
    assert a.campaign.leads.count() == 1
    a.campaign.public_key = None
    a.campaign.save()
    assert visitor.get("/").status_code == 404
    assert change(a, "remove", id=item["id"]).status_code == 200
    assert change(b, "managed", hostname="foo").status_code == 409


def test_reassign(monkeypatch):
    a, b = account("alpha"), account("beta")
    assert change(a, "custom", hostname=host).status_code == 409
    sub = pro(a)
    pro(b)
    one = change(a, "custom", hostname=host.upper() + ".").json()["items"][0]
    two = change(b, "custom", hostname=host).json()["items"][0]
    visitor = APIClient(HTTP_HOST=host)
    assert visitor.get(a.page).status_code == 404
    records = {"TXT": one["proof"], "CNAME": "edge.pages.localhost."}

    def resolve(name, kind, **kwargs):
        assert name == ("_waitlify." if kind == "TXT" else "") + host + "."
        return [SimpleNamespace(strings=[records["TXT"].encode()], target=records["CNAME"])]

    monkeypatch.setattr(dns.resolver, "resolve", resolve)
    tasks.verify(one["id"])
    tasks.verify(two["id"])
    assert visitor.get(a.page).status_code == 200
    assert visitor.get(b.page).status_code == 404
    sub.status = "canceled"
    sub.save()
    assert visitor.get(a.page).status_code == 404
    assert a.client.get(a.page).status_code == 200
    sub.status = "active"
    sub.save()
    records["TXT"] = two["proof"]
    tasks.verify(two["id"])
    assert "still assigned" in b.client.get(b.path).json()["items"][0]["error"]
    tasks.verify(one["id"])
    assert a.client.get(a.path).json()["items"][0]["state"] == "expired"
    assert visitor.get(a.page).status_code == 404
    tasks.verify(two["id"])
    assert visitor.get(b.page).status_code == 200
    assert visitor.post(a.page + "registrations/", {}, format="json").status_code == 404
    assert change(a, "remove", id=two["id"]).status_code == 404
    assert change(b, "remove", id=two["id"]).status_code == 200
    tasks.verify(two["id"])
    assert visitor.get(b.page).status_code == 404


def test_expiry(monkeypatch):
    a = account("alpha")
    pro(a)
    item = change(a, "custom", hostname=host).json()["items"][0]

    def timeout(*args, **kwargs):
        raise dns.exception.Timeout

    monkeypatch.setattr(dns.resolver, "resolve", timeout)
    tasks.verify(item["id"])
    row = CampaignDomain.objects.get()
    assert "unavailable" in row.error
    row.verified = True
    row.expires = now() - timedelta(seconds=1)
    row.save()
    assert APIClient(HTTP_HOST=host).get(a.page).status_code == 404
    result = change(a, "retry", id=item["id"]).json()["items"][0]
    assert result["proof"] != item["proof"]

    def remove_during_lookup(row):
        row.delete()
        return ""

    monkeypatch.setattr(tasks, "inspect_dns", remove_during_lookup)
    tasks.verify(item["id"])
    assert not CampaignDomain.objects.exists()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("quota", [True, False])
def test_allocation(monkeypatch, quota):
    a = account("alpha")
    b = account("beta", a.owner if quota else None)
    monkeypatch.setitem(PLANS["Free"], "managed", 1)
    barrier = Barrier(2)

    def claim(user):
        try:
            barrier.wait(timeout=5)
            return change(
                user, "managed", hostname=user.campaign.slug if quota else "same"
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(claim, [a, b])) == [200, 409]


def test_removal_between_resolution_and_signup(monkeypatch):
    from modules.leads import views

    a = account("alpha")
    item = change(a, "managed", hostname="demo").json()["items"][0]
    visitor = APIClient(HTTP_HOST=item["hostname"])
    register = views.register

    def revoke(*args, **kwargs):
        CampaignDomain.objects.get(pk=item["id"]).delete()
        return register(*args, **kwargs)

    monkeypatch.setattr(views, "register", revoke)
    body = {
        "revision": visitor.get(a.page).json()["revision"],
        "name": "Example",
        "email": "lead@example.test",
        "consent": True,
        "answers": [],
    }
    assert visitor.post(a.page + "registrations/", body, format="json").status_code == 404
    assert not a.campaign.leads.exists()


def test_allocation_budget_preserves_removal():
    a = account("budget")
    for i in range(10):
        response = change(a, "managed", hostname=f"budget{i}")
        assert response.status_code == 200
        assert change(a, "remove", id=response.data["items"][0]["id"]).status_code == 200
    assert change(a, "managed", hostname="another").status_code == 429


def test_certificate_tracks_publication():
    a = account("issue")
    item = change(a, "managed", hostname="issue").json()["items"][0]
    path = "/internal/certificate/?domain=" + item["hostname"]
    assert a.client.get(path, HTTP_HOST="api:8000").status_code == 204
    a.campaign.public_key = None
    a.campaign.save()
    assert a.client.get(path, HTTP_HOST="api:8000").status_code == 403
