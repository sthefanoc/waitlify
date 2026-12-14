from django.urls import path

from modules.leads.dashboard import Analytics, Export, Inspect, Search
from modules.questionnaires.views import Questionnaire

from .views import Collection, Detail

urlpatterns = [
    path("<uuid:pk>/leads/search/", Search.as_view()),
    path("<uuid:pk>/leads/export/", Export.as_view()),
    path("<uuid:pk>/leads/<uuid:lead_id>/", Inspect.as_view()),
    path("<uuid:pk>/leads/analytics/", Analytics.as_view()),
    path("<uuid:pk>/questionnaire/", Questionnaire.as_view()),
    path("", Collection.as_view(), name="campaign-list"),
    path("<uuid:pk>/", Detail.as_view(), name="campaign-detail"),
]
