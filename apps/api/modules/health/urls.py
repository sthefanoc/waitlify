from django.urls import path

from .views import HealthView, Ready

urlpatterns = [
    path("ready/", Ready.as_view()),
    path("health/", HealthView.as_view(), name="health"),
]
