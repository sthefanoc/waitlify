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
