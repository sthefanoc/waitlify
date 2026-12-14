from django.urls import path

from .views import Collection, Detail

urlpatterns = [
    path("", Collection.as_view(), name="campaign-list"),
    path("<uuid:pk>/", Detail.as_view(), name="campaign-detail"),
]
