import logging
from time import monotonic

from django.conf import settings
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe


@require_safe
def frontend(request, asset=None):
    path = settings.CAMPAIGN_BUILD / (asset or "index.html")
    if not path.is_file():
        raise Http404
    return FileResponse(path.open("rb"))


class Telemetry:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = monotonic()
        response = self.get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        logging.getLogger("http").info(
            "response",
            extra={"status": response.status_code, "ms": round((monotonic() - start) * 1000)},
        )
        return response
