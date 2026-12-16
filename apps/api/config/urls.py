from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from config.operations import frontend
from modules.billing.views import Billing, Hook
from modules.campaigns.domain_views import Domains
from modules.campaigns.views import PublicPage
from modules.leads.views import Registration
from modules.notifications.views import EmailSettings, Unsubscribe
from modules.payments.views import Settings, Status, Webhook

urlpatterns = [
    path("api/campaigns/<uuid:pk>/domains/", Domains.as_view()),
    path("api/billing/", Billing.as_view()),
    path("api/billing/webhook/", Hook.as_view()),
    path("api/campaigns/<uuid:pk>/payments/", Settings.as_view()),
    path("api/public/payment/", Status.as_view()),
    path("api/stripe/webhook/", Webhook.as_view()),
    path("api/campaigns/<uuid:pk>/email/", EmailSettings.as_view()),
    path("api/public/unsubscribe/", Unsubscribe.as_view()),
    path(
        "api/public/campaigns/<slug:slug>/<uuid:public_key>/registrations/", Registration.as_view()
    ),
    path(
        "api/public/campaigns/<slug:slug>/<uuid:public_key>/",
        PublicPage.as_view(),
        name="public-page",
    ),
    path("admin/", admin.site.urls),
    path("api/", include("modules.health.urls")),
    path("api/auth/", include("modules.accounts.urls")),
    path("api/campaigns/", include("modules.campaigns.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

urlpatterns += [
    re_path(r"^(?P<asset>assets/[a-zA-Z0-9_-]+\.(?:js|css))$", frontend),
    re_path(r"^(?!(?:api|admin|assets)(?:/|$)).*$", frontend),
]
