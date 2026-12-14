import pytest
from django.urls import reverse
from rest_framework.test import APIClient


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


def test_health_route_is_stable() -> None:
    assert reverse("health") == "/api/health/"


def test_health_is_public_and_reports_ok(api_client: APIClient) -> None:
    response = api_client.get("/api/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_rejects_writes(api_client: APIClient) -> None:
    response = api_client.post("/api/health/")

    assert response.status_code == 405


def test_schema_documents_health_endpoint(api_client: APIClient) -> None:
    response = api_client.get(reverse("schema"))

    assert response.status_code == 200
    assert b"/api/health/" in response.content
    assert b"health_retrieve" in response.content


def test_docs_page_is_served(api_client: APIClient) -> None:
    response = api_client.get(reverse("docs"))

    assert response.status_code == 200
