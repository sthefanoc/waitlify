from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import HealthSerializer


class HealthView(APIView):
    """Liveness probe.

    Explicit public exception to the authenticated-by-default API policy: it performs no
    authentication, touches no tenant data and only reports that the process is serving.
    """

    authentication_classes = ()
    permission_classes = (AllowAny,)

    @extend_schema(
        operation_id="health_retrieve",
        summary="Report API liveness",
        tags=["health"],
        auth=[],
        responses={200: HealthSerializer},
    )
    def get(self, request: Request) -> Response:
        return Response(HealthSerializer({"status": "ok"}).data)


class Ready(HealthView):
    @extend_schema(auth=[], responses={200: HealthSerializer, 503: dict})
    def get(self, request):
        from django.conf import settings
        from django.db import DatabaseError, connection
        from redis import Redis, RedisError
        from redis.backoff import NoBackoff
        from redis.retry import Retry

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            for url in (settings.CACHES["default"]["LOCATION"], settings.CELERY_BROKER_URL):
                with Redis.from_url(
                    url, socket_connect_timeout=1, socket_timeout=1, retry=Retry(NoBackoff(), 0)
                ) as client:
                    client.ping()
        except (DatabaseError, RedisError):
            return Response({"status": "unavailable"}, status=503)
        return Response({"status": "ok"})
