import logging

import pytest
from redis import Redis, RedisError

from config.logging import JsonFormatter


@pytest.mark.django_db
def test_failure_is_generic_and_liveness_independent(client, monkeypatch, settings):
    monkeypatch.setitem(settings.CACHES["default"], "LOCATION", "redis://localhost")

    def fail(self):
        raise RedisError("private connection details")

    monkeypatch.setattr(Redis, "ping", fail)
    result = client.get("/api/ready/")
    assert result.status_code == 503
    assert result.json() == {"status": "unavailable"}
    assert client.get("/api/health/").status_code == 200


def test_logs_exclude_request_text():
    record = logging.makeLogRecord({"msg": "/reset-password/private"})
    assert "private" not in JsonFormatter().format(record)


@pytest.mark.django_db
def test_backlog_alarm():
    from datetime import timedelta

    from django.core.management import call_command
    from django.core.management.base import CommandError
    from django.utils.timezone import now

    from modules.accounts.models import User
    from modules.notifications.models import Delivery

    call_command("check_backlog")
    user = User.objects.create_user(email="backlog@example.test")
    Delivery.objects.create(user=user, kind="reset", due=now() - timedelta(minutes=11))
    with pytest.raises(CommandError, match="overdue"):
        call_command("check_backlog")
