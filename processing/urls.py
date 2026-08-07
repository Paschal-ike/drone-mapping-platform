from django.urls import path

from processing import views

app_name = "processing"

urlpatterns = [
    path("surveys/<int:survey_id>/start/", views.start_processing_view, name="start_processing"),
    path("surveys/<int:survey_id>/clear/", views.clear_failed_job_view, name="clear_failed_job"),
    path("surveys/<int:survey_id>/status/", views.processing_status, name="processing_status"),
    path("surveys/<int:survey_id>/orthomosaic/", views.download_orthomosaic, name="download_orthomosaic"),
    path("surveys/<int:survey_id>/model/", views.download_model, name="download_model"),
]
