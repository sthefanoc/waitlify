from django.urls import path

from modules.leads.views import Registration

from .views import PublicPage

base = "api/public/campaigns/<slug:slug>/<uuid:public_key>/"
urlpatterns = [
    path(base, PublicPage.as_view()),
    path(base + "registrations/", Registration.as_view()),
]
