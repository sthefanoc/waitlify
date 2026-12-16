import re

from django.conf import settings
from django.core.exceptions import DisallowedHost
from django.http import FileResponse, HttpResponse, HttpResponseNotFound
from django.http.request import split_domain_port
from django.utils.cache import add_never_cache_headers
from django.utils.html import format_html

from .domains import entitled, state, valid, zone
from .models import CampaignDomain


def live(row):
    return state(row, row.kind == "custom" and entitled(row.campaign.owner_id)) == "active"


def shell(campaign):
    index = settings.CAMPAIGN_BUILD / "index.html"
    if not index.is_file():
        return HttpResponse(status=503)
    canonical = settings.FRONTEND_URL.rstrip("/") + campaign.public_path
    metadata = format_html(
        '<link rel="canonical" href="{}"><meta name="campaign" content="{}">',
        canonical,
        campaign.public_path,
    )
    return HttpResponse(index.read_text().replace("</head>", metadata + "</head>"))


class PublicHosts:
    """Keep normal Django host validation. Only exact live aliases enter the public URLconf."""

    def __init__(self, get_response):
        zone()  # Reject wildcard application hosts before handling any request.
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.path_info == "/internal/certificate/"
            and request.META.get("HTTP_HOST") == "api:8000"
        ):
            return certificate(request)
        try:
            request.get_host()
        except DisallowedHost:
            host, port = split_domain_port(request.META.get("HTTP_HOST", ""))
            if not valid(host) or (port and (len(port) > 5 or not 0 < int(port) <= 65535)):
                return HttpResponse(status=400)
            response = self.public(request, host)
            add_never_cache_headers(response)
            response.cookies.clear()
            response["X-Frame-Options"] = "DENY"
            response["X-Content-Type-Options"] = "nosniff"
            response["Referrer-Policy"] = "no-referrer"
            return response
        return self.get_response(request)

    def public(self, request, host):
        row = authorized(host)
        if not row:
            return HttpResponseNotFound()
        campaign = row.campaign
        path = request.path_info
        if request.method in ("GET", "HEAD"):
            if path == "/":
                return shell(campaign)
            if re.fullmatch(r"/assets/[a-zA-Z0-9_-]+\.(js|css)", path):
                asset = settings.CAMPAIGN_BUILD / path[1:]
                if asset.is_file():
                    return FileResponse(asset.open("rb"))
        base = f"/api/public/campaigns/{campaign.slug}/{campaign.public_key}/"
        if (request.method, path) not in {("GET", base), ("POST", base + "registrations/")}:
            return HttpResponseNotFound()
        request.domain_id = row.pk
        request.urlconf = "modules.campaigns.public_urls"
        request.META["HTTP_HOST"] = settings.ALLOWED_HOSTS[0]
        request.META.pop("HTTP_COOKIE", None)
        request.COOKIES = {}
        return self.get_response(request)


def authorized(host):
    if not valid(host):
        return None
    row = (
        CampaignDomain.objects.select_related("campaign")
        .filter(
            hostname=host,
            verified=True,
            campaign__status="active",
            campaign__public_key__isnull=False,
        )
        .first()
    )
    return row if row and live(row) else None


def certificate(request):
    host = request.GET.get("domain", "")
    if request.method == "GET" and (host in settings.ALLOWED_HOSTS or authorized(host)):
        return HttpResponse(status=204)
    return HttpResponse(status=403)
