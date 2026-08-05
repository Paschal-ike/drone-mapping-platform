from django.urls import path

from measurements import views

app_name = "measurements"

urlpatterns = [
    path("surveys/<int:survey_id>/", views.measurement_list, name="measurement_list"),
    path("surveys/<int:survey_id>/new/", views.measurement_create, name="measurement_create"),
    path("<int:pk>/delete/", views.measurement_delete, name="measurement_delete"),
]
