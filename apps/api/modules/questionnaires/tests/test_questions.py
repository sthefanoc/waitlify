from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import IntegrityError, connections, transaction
from rest_framework.test import APIClient

from modules.accounts.models import User
from modules.campaigns.models import Campaign
from modules.campaigns.serializers import PublicPageSerializer
from modules.questionnaires.models import Question

pytestmark = pytest.mark.django_db
short = {"kind": "short_text", "label": "Role"}
choice = {"kind": "single_choice", "label": "Plan", "options": ["A", "B"]}


@pytest.fixture
def setup():
    user = User.objects.create_user(email="a@example.com")
    campaign = Campaign.objects.create(owner=user, name="Example", slug="example")
    client = APIClient()
    client.force_login(user)
    return client, campaign, f"/api/campaigns/{campaign.pk}/questionnaire/"


def save(client, url, questions):
    doc = client.get(url).json()
    return client.put(url, {**doc, "questions": questions}, format="json")


@pytest.mark.parametrize(
    "bad",
    [
        {"kind": "html"},
        {"label": " "},
        {"label": 123},
        {"label": "<svg>"},
        {"description": "x" * 501},
        {"required": "false"},
        {"max_length": True},
        {"max_length": 201},
        {"max_length": 0},
        {"options": ["a", "b"]},
        {"owner": "x"},
        {"kind": "boolean", "max_length": 1},
        *[
            {**choice, "options": items}
            for items in [
                ["a"],
                ["A", " a "],
                [" ", "b"],
                [1, 2],
                ["a", "<b>"],
                ["a", "x" * 81],
                list("abcdefghijklm"),
                {},
            ]
        ],
    ],
)
def test_invalid(setup, bad):
    client, c, url = setup
    assert save(client, url, [{**short, **bad}]).status_code == 400
    assert not c.questions.exists()


def test_lifecycle(setup):
    client, c, url = setup
    assert save(client, url, [short] * 26).status_code == 400
    a, b = save(client, url, [short, choice]).json()["questions"]
    assert a["max_length"] == 200
    assert save(client, url, [b, a]).json()["questions"] == [b, a]
    assert save(client, url, [{**b, "label": "changed"}, b]).status_code == 400
    assert client.get(url).json()["questions"] == [b, a]
    updated = save(client, url, [{**a, "kind": "long_text", "max_length": None}]).json()[
        "questions"
    ]
    assert updated[0]["id"] != a["id"]
    assert updated[0]["max_length"] == 2000
    assert save(client, url, [b]).status_code == 400
    c.delete()
    assert not Question.objects.exists()


def test_access_and_publication(setup):
    client, c, url = setup
    visitor = APIClient(enforce_csrf_checks=True)
    assert visitor.get(url).status_code == 403
    assert visitor.put(url, {}, format="json").status_code == 403
    visitor.force_login(c.owner)
    assert visitor.put(url, {}, format="json").status_code == 403
    stranger = APIClient()
    stranger.force_login(User.objects.create_user(email="b@example.com"))
    assert stranger.get(url).status_code == stranger.put(url, {}, format="json").status_code == 404
    other = Campaign.objects.create(
        owner=User.objects.get(email="b@example.com"), name="Other", slug="other"
    )
    foreign = Question.objects.create(campaign=other, kind="boolean", label="Secret", position=0)
    assert save(client, url, [{**short, "id": str(foreign.pk)}]).status_code == 400
    detail = url.removesuffix("questionnaire/")
    page = client.patch(detail, {"status": "active", "publish": True}, format="json").json()
    path = "/api/public/campaigns/" + page["public_path"][3:] + "/"
    visitor.logout()
    questions = [
        short,
        {**short, "kind": "long_text"},
        choice,
        {**choice, "kind": "multiple_choice"},
        {"kind": "boolean", "label": "Ready", "required": True},
    ]
    assert save(client, url, questions).status_code == 200
    assert visitor.get(path).json()["questions"] == [
        {"description": "", "options": [], "required": False, **q} for q in questions
    ]
    c.refresh_from_db()
    client.patch(detail, {"publish": False}, format="json")
    assert visitor.get(path).status_code == 404
    assert PublicPageSerializer(c).data["questions"] == []


@pytest.mark.django_db(transaction=True)
def test_race_and_deferred_order(setup):
    client, c, url = setup
    doc = client.get(url).json()
    barrier = Barrier(2)

    def submit(label):
        try:
            browser = APIClient()
            browser.force_authenticate(c.owner)
            barrier.wait(timeout=5)
            return browser.put(
                url, {**doc, "questions": [{**short, "label": label}]}, format="json"
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(submit, ["First", "Second"])) == [200, 409]
    with pytest.raises(IntegrityError), transaction.atomic():
        Question.objects.create(campaign=c, position=0, kind="boolean", label="duplicate")
    assert c.questions.count() == 1
