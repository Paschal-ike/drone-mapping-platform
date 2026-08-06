from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from api.viewsets import (
    DroneSurveyViewSet,
    MeasurementViewSet,
    ProjectViewSet,
    SiteViewSet,
    UploadedFileViewSet,
)

router = DefaultRouter()
router.register("projects", ProjectViewSet, basename="project")
router.register("sites", SiteViewSet, basename="site")
router.register("surveys", DroneSurveyViewSet, basename="survey")
router.register("uploads", UploadedFileViewSet, basename="uploadedfile")
router.register("measurements", MeasurementViewSet, basename="measurement")

app_name = "api"

urlpatterns = [
    path("v1/", include(router.urls)),
    path("v1/auth-token/", obtain_auth_token, name="auth-token"),
]
