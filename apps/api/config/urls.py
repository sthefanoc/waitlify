from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from modules.campaigns.views import PublicPage
from modules.leads.views import Registration
from modules.notifications.views import EmailSettings, Unsubscribe

urlpatterns = [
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
