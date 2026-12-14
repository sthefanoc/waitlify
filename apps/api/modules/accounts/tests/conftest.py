import pytest
from django.core.cache import cache

from modules.accounts.models import User

from .support import OTHER_PASSWORD, PASSWORD, Browser


@pytest.fixture(autouse=True)
def _clear_throttle_cache():
    """Throttle history lives in the cache; isolate every test."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def browser() -> Browser:
    return Browser()


@pytest.fixture
def user(db) -> User:
    return User.objects.create_user(
        email="owner@example.com", password=PASSWORD, first_name="Olive", last_name="Owner"
    )


@pytest.fixture
def other_user(db) -> User:
    return User.objects.create_user(
        email="other@example.com", password=OTHER_PASSWORD, first_name="Otto", last_name="Other"
    )


@pytest.fixture
def signed_in(user) -> Browser:
    browser = Browser()
    response = browser.login(user.email, PASSWORD)
    assert response.status_code == 200
    return browser
