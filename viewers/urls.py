from django.urls import path

from viewers import views

app_name = "viewers"

urlpatterns = [
    path("surveys/<int:survey_id>/2d/", views.viewer_2d, name="viewer_2d"),
]
