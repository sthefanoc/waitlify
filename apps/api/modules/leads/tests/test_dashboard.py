import csv
import json
import uuid
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils.timezone import now
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.campaigns.models import Campaign
from modules.leads.models import Lead
from modules.leads.reporting import safe_cell

pytestmark = pytest.mark.django_db


@pytest.fixture
def dashboard():
    owner = User.objects.create_user(email="first@example.org")
    campaign = Campaign.objects.create(owner=owner, name="One", slug="one", capacity=10)
    lead = campaign.leads.create(name='=Å,"hi"', email="+one@example.org")
    q = {
        "id": str(uuid.uuid4()),
        "kind": "multiple_choice",
        "label": "Old",
        "options": ["A", "B"],
        "position": 0,
        "required": False,
        "description": "",
        "max_length": None,
    }
    lead.answers.create(question_id=q["id"], definition=q, value=["A", "B"])
    second = campaign.leads.create(name="Two", email="two@example.org")
    second.answers.create(question_id=q["id"], definition={**q, "label": "New"}, value=["A"])
    client = APIClient()
    client.force_authenticate(owner)
    return client, f"/api/campaigns/{campaign.pk}/leads/", campaign, lead, q


def test_scope(dashboard):
    client, url, campaign, lead, _ = dashboard
    other = User.objects.create_user(email="other@example.org")
    own = Campaign.objects.create(owner=other, slug="own", name="Own")
    for actor, status in [(None, 403), (other, 404)]:
        client.force_authenticate(actor)
        for res in [
            client.get(url + "analytics/"),
            client.get(f"{url}{lead.id}/"),
            client.post(url + "search/", {}, format="json"),
            client.post(url + "export/", {}, format="json"),
        ]:
            assert res.status_code == status
            assert "no-store" in res["Cache-Control"]
    assert client.get(f"/api/campaigns/{own.id}/leads/{lead.id}/").status_code == 404
    csrf = APIClient(enforce_csrf_checks=True)
    csrf.force_login(campaign.owner)
    assert csrf.post(url + "export/", {}, format="json").status_code == 403


def test_history_export(dashboard, django_assert_num_queries):
    client, url, _, lead, q = dashboard
    detail = client.get(f"{url}{lead.id}/").json()
    assert detail["history"] == [{"definition": q, "value": ["A", "B"]}]
    filters = {"definition": q, "selection": "A", "search": "Å"}
    result = client.post(url + "search/", filters, format="json").json()
    assert result["total"] == 1
    assert result["rows"][0]["id"] == str(lead.pk)
    with django_assert_num_queries(2):
        response = client.post(url + "export/", filters, format="json")
        data = b"".join(response.streaming_content).decode("utf-8-sig")
    assert "no-store" in response["Cache-Control"]
    [record] = csv.DictReader(StringIO(data))
    assert record["name"] == "'" + lead.name
    assert record["email"] == "'" + lead.email
    assert json.loads(record["answers_json"]) == detail["history"]
    for prefix in ("\t", "\n", "\r", " -", "@", "+", "="):
        assert safe_cell(prefix + "test").startswith("'")


def test_metrics_and_removal(dashboard, django_assert_num_queries):
    client, url, campaign, lead, _ = dashboard
    campaign.leads.create(name="Skipped", email="skip@example.org")
    with django_assert_num_queries(3):
        report = client.get(url + "analytics/").json()
    assert report["total"] == 3
    assert report["utilization"] == 0.3
    assert {q["definition"]["label"]: q["counts"] for q in report["questions"]} == {
        "Old": {"A": 1, "B": 1},
        "New": {"A": 1, "B": 0},
    }
    campaign.leads.filter(pk=lead.pk).update(consented_at=now() - timedelta(days=181))
    call_command("purge_leads")
    assert client.get(f"{url}{lead.id}/").status_code == 404
    assert client.get(url + "analytics/").json()["total"] == 2
    campaign.leads.all().delete()
    assert client.get(url + "analytics/").json()["questions"] == []


def test_pages_and_scale(dashboard, django_assert_num_queries):
    client, url, campaign, lead, _ = dashboard
    Lead.objects.bulk_create(
        [Lead(campaign=campaign, name="Test", email=f"{i}@example.org") for i in range(220)]
    )
    midnight = now().replace(hour=0, minute=0, second=0, microsecond=0)
    campaign.leads.update(consented_at=midnight)
    campaign.leads.filter(pk=lead.pk).update(consented_at=midnight - timedelta(microseconds=1))
    day = midnight.date().isoformat()

    def search(**params):
        return client.post(url + "search/", params, format="json")

    with django_assert_num_queries(3):
        first = search(start=day, end=day, size=100, search="EXAMPLE").json()
    assert first["total"] == 221
    second = search(start=day, size=100, page=2).json()
    ids = [r["id"] for r in first["rows"] + second["rows"]]
    assert len(set(ids)) == 200
    assert ids == sorted(ids, reverse=True)
    assert [r["email"] for r in search(sort="email").json()["rows"]] == list(
        campaign.leads.order_by("email").values_list("email", flat=True)[:20]
    )
    for invalid in [
        {"page": 0},
        {"size": 101},
        {"sort": "id"},
        {"selection": "X"},
        {"start": day, "end": "2000-01-01"},
        {"owner": 1},
    ]:
        assert search(**invalid).status_code == 400
    with django_assert_num_queries(2):
        assert len(list(client.post(url + "export/", {}, format="json").streaming_content)) == 223


def test_saved_types(dashboard):
    client, url, _, lead, q = dashboard
    for position, (kind, value) in enumerate(
        [("boolean", False), ("short_text", "private"), ("single_choice", "A")], 1
    ):
        definition = {
            **q,
            "id": str(uuid.uuid4()),
            "position": position,
            "kind": kind,
            "options": q["options"] if kind == "single_choice" else [],
            "max_length": 20 if kind == "short_text" else None,
        }
        lead.answers.create(question_id=definition["id"], definition=definition, value=value)
        filters = {"definition": definition}
        if kind != "short_text":
            filters["selection"] = "false" if kind == "boolean" else "A"
        assert client.post(url + "search/", filters, format="json").json()["total"] == 1
    report = client.get(url + "analytics/").json()
    assert "private" not in str(report)
    assert {"true": 0, "false": 1} in [r["counts"] for r in report["questions"]]
    assert [a["value"] for a in client.get(f"{url}{lead.pk}/").json()["history"]] == [
        ["A", "B"],
        False,
        "private",
        "A",
    ]
