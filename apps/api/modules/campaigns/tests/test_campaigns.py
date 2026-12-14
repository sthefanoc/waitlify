from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import IntegrityError, connections, transaction
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.campaigns.models import Campaign

pytestmark = pytest.mark.django_db
URL = "/api/campaigns/"
DATA = {"name": "Orbit", "slug": "Orbit_Show  Day"}


@pytest.fixture
def owner():
    return User.objects.create_user(email="owner@example.com")


@pytest.fixture
def client(owner):
    browser = APIClient(enforce_csrf_checks=True)
    browser.force_login(owner)
    token = browser.get("/api/auth/csrf/").json()["csrf_token"]
    browser.credentials(HTTP_X_CSRFTOKEN=token)
    return browser


@pytest.fixture
def campaign(owner):
    return Campaign.objects.create(owner=owner, name="Private", slug="private")


def test_crud(client, owner):
    result = client.post(URL, DATA, format="json")
    assert result.status_code == 201
    item = result.json()
    assert item["slug"] == "orbit-show-day"
    assert item["status"] == "draft"
    assert "owner" not in item
    assert str(owner.campaigns.get().pk) == item["id"]
    path = URL + item["id"] + "/"
    assert client.get(path).json() == item
    changes = {"name": "New", "launch_date": "2030-05-06", "description": "Hello"}
    edited = client.patch(path, changes, format="json").json()
    assert changes.items() <= edited.items()
    assert edited["updated_at"] != item["updated_at"]
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.post(URL, DATA, format="json").status_code == 201


@pytest.mark.parametrize("method", ["get", "post", "patch", "delete"])
def test_auth_and_csrf(method, campaign, owner):
    browser = APIClient(enforce_csrf_checks=True)
    path = URL if method == "post" else f"{URL}{campaign.pk}/"
    assert getattr(browser, method)(path).status_code == 403
    assert browser.get(URL).status_code == 403
    browser.force_login(owner)
    if method != "get":
        assert getattr(browser, method)(path, DATA, format="json").status_code == 403


def test_isolation(client, campaign):
    other = User.objects.create_user(email="other@example.com")
    foreign = other.campaigns.create(name="Hidden", slug="hidden", status="active")
    path = f"{URL}{foreign.pk}/"
    assert client.get(path).json() == client.get(f"{URL}{uuid4()}/").json()
    assert client.get(path).status_code == 404
    assert client.patch(path, DATA, format="json").status_code == 404
    assert client.delete(path).status_code == 404
    foreign.refresh_from_db()
    assert foreign.name == "Hidden"
    assert client.get(URL).json()["count"] == 1
    for query in ("search=Hidden", "status=active"):
        assert client.get(URL + "?" + query).json()["count"] == 0
    collision = client.post(URL, {**DATA, "slug": "Hidden"}, format="json")
    assert collision.status_code == 400
    assert collision.json() == {"slug": ["This slug is unavailable."]}
    own = f"{URL}{campaign.pk}/"
    assert client.patch(own, {"slug": "hidden"}, format="json").status_code == 400
    for key in ("owner", "owner_id", "id", "created_at", "unknown"):
        payload = {**DATA, key: str(other.pk)}
        assert client.post(URL, payload, format="json").status_code == 400
        assert client.patch(own, payload, format="json").status_code == 400
    campaign.refresh_from_db()
    assert campaign.slug == "private"
    assert campaign.owner_id != other.pk


def test_pagination(client, owner):
    Campaign.objects.bulk_create(
        [Campaign(owner=owner, name="Match", slug=f"test-{i}") for i in range(21)]
    )
    first = client.get(URL + "?search=MAT&status=draft").json()
    assert first["count"] == 21
    assert len(first["results"]) == 20
    assert first["next"]
    assert len(client.get(URL + "?page=2").json()["results"]) == 1
    assert client.get(URL + "?status=fake").status_code == 400


def test_lifecycle(client, campaign):
    path = f"{URL}{campaign.pk}/"
    for status, code in [
        ("paused", 400),
        ("active", 200),
        ("draft", 400),
        ("paused", 200),
        ("active", 200),
        ("archived", 200),
        ("active", 400),
        ("draft", 200),
    ]:
        response = client.patch(path, {"status": status}, format="json")
        assert response.status_code == code
        if code == 200:
            assert response.json()["status"] == status


@pytest.mark.parametrize(
    "fields", [{"name": " "}, {"slug": "!!!"}, {"status": "active"}, {"launch_date": "invalid"}]
)
def test_bad_input(client, fields):
    assert client.post(URL, {**DATA, **fields}, format="json").status_code == 400


@pytest.mark.parametrize(
    "fields",
    [{"slug": "UPPER"}, {"slug": "x--y"}, {"status": "other"}, {"name": " "}, {"slug": "private"}],
)
def test_database_constraints(campaign, fields):
    with pytest.raises(IntegrityError), transaction.atomic():
        Campaign.objects.create(owner=campaign.owner, **{"name": "B", "slug": "valid", **fields})


@pytest.mark.django_db(transaction=True)
def test_concurrent_slug_claims(owner):
    other = User.objects.create_user(email="second@example.com")
    barrier = Barrier(2, timeout=10)

    def claim(user):
        try:
            browser = APIClient()
            browser.force_login(user)
            barrier.wait()
            return browser.post(URL, DATA, format="json").status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(claim, [owner, other])) == [201, 400]
    assert Campaign.objects.filter(slug="orbit-show-day").count() == 1


def public_url(item):
    return "/api/public/campaigns/" + item["public_path"].removeprefix("/p/") + "/"


@pytest.mark.parametrize(
    "revocation", [{"status": "paused"}, {"status": "archived"}, {"publish": False}]
)
def test_public_visibility(client, campaign, revocation):
    path = f"{URL}{campaign.pk}/"
    visitor = APIClient()

    def edit(**data):
        response = client.patch(path, data, format="json")
        assert response.status_code == 200
        return response.json()

    assert client.patch(path, {"publish": True}, format="json").status_code == 400
    assert edit(status="active")["public_path"] is None
    page = {
        "brand": "Studio",
        "headline": "Launch",
        "supporting_text": "See you soon",
        "theme": "forest",
        "centered": False,
        "show_countdown": False,
        "cta": "Copy",
    }
    url = public_url(edit(**page, launch_date="2030-03-01", publish=True))
    for browser in (visitor, client):
        response = browser.get(url)
        assert response.status_code == 200
        assert "no-store" in response["Cache-Control"]
        data = response.json()
        assert len(data.pop("revision")) == 64
        assert data == {**page, "launch_date": None, "questions": []}
        assert browser.patch(url, {}, format="json").status_code == 405
    assert public_url(edit(show_countdown=True)) == url
    assert visitor.get(url).json()["launch_date"] == "2030-03-01"
    assert edit(**revocation)["public_path"] is None
    assert visitor.get(url).status_code == 404
    if revocation.get("status") == "archived":
        edit(status="draft")
    assert edit(status="active")["public_path"] is None
    assert public_url(edit(publish=True)) != url
    assert visitor.get(url).status_code == 404


def test_stale_links(client, campaign):
    path = f"{URL}{campaign.pk}/"

    def publish(slug):
        return public_url(
            client.patch(
                path, {"slug": slug, "status": "active", "publish": True}, format="json"
            ).json()
        )

    old = publish("New_slug")
    assert "/new-slug/" in old
    assert client.get(old).status_code == 200
    publish("changed")
    assert client.get(old).status_code == 404
    current = publish("new-slug")
    assert current != old
    assert client.delete(path).status_code == 204
    other = User.objects.create_user(email="other@example.com")
    replacement = other.campaigns.create(
        name="Other", slug="new-slug", status="active", public_key=uuid4()
    )
    assert (
        client.patch(
            f"{URL}{replacement.pk}/", {"headline": "Changed", "publish": False}, format="json"
        ).status_code
        == 404
    )
    assert client.get(current).status_code == 404
    assert client.get(public_url({"public_path": replacement.public_path})).status_code == 200


@pytest.mark.parametrize(
    "data",
    [
        {"brand": " "},
        {"headline": "<script>"},
        {"cta": "x" * 41},
        {"theme": "url(javascript:x)"},
        {"supporting_text": "x" * 1001},
        {"show_countdown": "false"},
        {"centered": 1},
        {"publish": "yes"},
        {"public_path": "fake"},
        {"public_key": str(uuid4())},
        {"url": "javascript:x"},
        {"css": "body{}"},
    ],
)
def test_page_validation(client, campaign, data):
    assert client.patch(f"{URL}{campaign.pk}/", data, format="json").status_code == 400


@pytest.mark.parametrize("data", [{"public_key": uuid4()}, {"theme": "unknown"}, {"cta": " "}])
def test_page_constraints(campaign, data):
    with pytest.raises(IntegrityError), transaction.atomic():
        Campaign.objects.filter(pk=campaign.pk).update(**data)
