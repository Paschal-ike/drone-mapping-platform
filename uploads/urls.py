from django.urls import path

from uploads import views

app_name = "uploads"

urlpatterns = [
    path("surveys/<int:survey_id>/", views.upload_page, name="upload_page"),
    path("surveys/<int:survey_id>/file/", views.upload_file, name="upload_file"),
    path("surveys/<int:survey_id>/archive/", views.upload_archive, name="upload_archive"),
    path("archive-jobs/<int:job_id>/status/", views.archive_import_status, name="archive_import_status"),
    path("files/<int:pk>/download/", views.download_file, name="download_file"),
    path("files/<int:pk>/preview/", views.preview_file, name="preview_file"),
]
