import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, connections, transaction
from django.utils.timezone import now
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.campaigns.models import Campaign
from modules.leads.models import Answer, Lead
from modules.questionnaires.models import KINDS, Question

pytestmark = pytest.mark.django_db


@pytest.fixture
def signup():
    cache.clear()
    owner = User.objects.create_user(email="owner@example.com")
    campaign = Campaign.objects.create(
        owner=owner, name="Test", slug="test", status="active", public_key=uuid.uuid4()
    )
    path = f"/api/public/campaigns/test/{campaign.public_key}/"
    for i, kind in enumerate(KINDS):
        Question.objects.create(
            campaign=campaign,
            position=i,
            label=kind,
            kind=kind,
            required=True,
            options=["A", "B"] if "choice" in kind else [],
            max_length=4 if "text" in kind else None,
        )
    doc = APIClient().get(path).json()
    body = {
        "name": " Visitor ",
        "email": " Test@Example.com ",
        "consent": True,
        "revision": doc["revision"],
        "answers": [
            {"question": q["id"], "value": v}
            for q, v in zip(doc["questions"], ["text", "long", "A", ["B"], False], strict=True)
        ],
    }
    return campaign, path + "registrations/", body


def post(path, data):
    return APIClient().post(path, data, format="json")


def test_retry_and_history(signup):
    campaign, path, body = signup
    first = post(path, body)
    retry = post(path, {**body, "email": "test@example.com", "name": "Other"})
    assert first.status_code == retry.status_code == 202
    assert first.json() == retry.json() == {"detail": "accepted"}
    assert "no-store" in first["Cache-Control"]
    lead = campaign.leads.get()
    assert lead.name == "Visitor"
    assert lead.email == "test@example.com"
    assert lead.answers.count() == 5
    campaign.questions.filter(position=2).update(options=["C", "D"], label="New")
    assert post(path, body).json() == {"detail": "stale"}
    campaign.questions.all().delete()
    row = lead.answers.get(definition__position=2)
    assert row.definition["options"] == ["A", "B"]
    assert row.value == "A"
    campaign.delete()
    assert not Lead.objects.exists()
    assert not Answer.objects.exists()


@pytest.mark.parametrize(
    ("index", "value"),
    [
        (0, " "),
        (0, "12345"),
        (1, True),
        (1, "12345"),
        (2, "C"),
        (2, ["A"]),
        (3, []),
        (3, "A"),
        (3, ["B", "B"]),
        (3, ["C"]),
        (4, 0),
        (4, "false"),
        (4, None),
    ],
)
def test_invalid_answers(signup, index, value):
    _, path, body = signup
    body["answers"][index]["value"] = value
    assert post(path, body).status_code == 400
    assert not Lead.objects.exists()


@pytest.mark.parametrize(
    "change",
    [
        {"name": " "},
        {"name": 12},
        {"email": "bad"},
        {"consent": False},
        {"consent": "true"},
        {"answers": []},
        {"campaign": "untrusted"},
    ],
)
def test_invalid_fields(signup, change):
    _, path, body = signup
    assert post(path, {**body, **change}).status_code == 400
    assert not Lead.objects.exists()


def test_scope(signup):
    campaign, path, body = signup
    owner = User.objects.create_user(email="other@example.com")
    other = Campaign.objects.create(owner=owner, name="Two", slug="two")
    foreign = Question.objects.create(campaign=other, position=0, label="Private", kind="boolean")
    client = APIClient()
    client.force_login(owner)
    assert (
        client.patch(f"/api/campaigns/{campaign.pk}/", {"capacity": 1}, format="json").status_code
        == 404
    )
    for key in [str(foreign.pk), str(uuid.uuid4()), body["answers"][0]["question"]]:
        extra = {"question": key, "value": True}
        assert post(path, {**body, "answers": [*body["answers"], extra]}).status_code == 400
    campaign.public_key = None
    campaign.save()
    assert post(path, body).status_code == 404
    assert not Lead.objects.exists()


def test_rollback(signup, monkeypatch):
    _, path, body = signup

    def fail(rows):
        raise IntegrityError

    monkeypatch.setattr(Answer.objects, "bulk_create", fail)
    with pytest.raises(IntegrityError):
        post(path, body)
    assert not Lead.objects.exists()


def test_limits(signup):
    _, path, body = signup
    assert post(path, {**body, "name": "x" * 262144}).status_code == 413
    for _ in range(19):
        assert post(path, {}).status_code == 400
    assert post(path, body).status_code == 429
    cache.clear()


def test_purge_and_constraints(signup):
    c, path, body = signup
    post(path, body)
    with pytest.raises(IntegrityError), transaction.atomic():
        Lead.objects.create(campaign=c, name="Other", email="test@example.com")
    call_command("purge_leads")
    assert c.leads.update(consented_at=now() - timedelta(days=181)) == 1
    call_command("purge_leads")
    assert not Answer.objects.exists()
    assert not Lead.objects.exists()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("duplicate", [True, False])
def test_race(signup, duplicate):
    c, path, body = signup
    c.capacity = 2 if duplicate else 1
    c.save()
    barrier = Barrier(2)

    def submit(email):
        try:
            barrier.wait(timeout=10)
            return post(path, {**body, "email": email}).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        codes = sorted(
            pool.map(submit, ["a@example.com", "A@example.com" if duplicate else "b@example.com"])
        )
    assert codes == ([202, 202] if duplicate else [202, 409])
    assert c.leads.count() == 1
    assert Answer.objects.count() == 5
    assert post(path, body).status_code == (202 if duplicate else 409)


def test_empty_questionnaire_and_reuse_across_campaigns(signup):
    c, path, body = signup
    assert post(path, body).status_code == 202
    other = Campaign.objects.create(
        owner=c.owner, name="Other", slug="other", status="active", public_key=uuid.uuid4()
    )
    url = f"/api/public/campaigns/other/{other.public_key}/"
    revision = APIClient().get(url).json()["revision"]
    assert (
        post(url + "registrations/", {**body, "answers": [], "revision": revision}).status_code
        == 202
    )
    assert other.leads.count() == 1
    assert not other.leads.get().answers.exists()
    assert "example.com" not in APIClient().get(url).content.decode()


def test_malformed_and_non_json(signup):
    _, path, _ = signup
    client = APIClient()
    result = client.post(path, '{"name":"private"', content_type="application/json")
    assert result.status_code == 400
    assert b"private" not in result.content
    assert client.post(path, "test", content_type="text/plain").status_code == 415


def test_owner_capacity_and_optional_question(signup):
    c, path, body = signup
    owner = APIClient()
    owner.force_login(c.owner)
    url = f"/api/campaigns/{c.pk}/"
    assert owner.patch(url, {"capacity": 0}, format="json").status_code == 400
    assert owner.patch(url, {"capacity": 1}, format="json").json()["capacity"] == 1
    c.questions.update(required=False)
    body.update(
        answers=[], revision=APIClient().get(path.removesuffix("registrations/")).json()["revision"]
    )
    assert post(path, body).status_code == 202
    assert (
        post(path, body).json()
        == post(path, {**body, "email": "new@example.com"}).json()
        == {"detail": "full"}
    )
    assert owner.patch(url, {"capacity": None}, format="json").json()["capacity"] is None
