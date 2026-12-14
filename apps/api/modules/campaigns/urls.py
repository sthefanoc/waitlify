from django.urls import path

from modules.questionnaires.views import Questionnaire

from .views import Collection, Detail

urlpatterns = [
    path("<uuid:pk>/questionnaire/", Questionnaire.as_view()),
    path("", Collection.as_view(), name="campaign-list"),
    path("<uuid:pk>/", Detail.as_view(), name="campaign-detail"),
]
