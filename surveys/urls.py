from django.urls import path

from surveys import views

app_name = "surveys"

urlpatterns = [
    path("sites/<int:site_pk>/new/", views.survey_create, name="survey_create"),
    path("<int:pk>/", views.survey_detail, name="survey_detail"),
    path("<int:pk>/edit/", views.survey_edit, name="survey_edit"),
    path("<int:pk>/approve/", views.survey_approve, name="survey_approve"),
    path("<int:pk>/reject/", views.survey_reject, name="survey_reject"),
    path("<int:pk>/archive/", views.survey_archive, name="survey_archive"),
]
