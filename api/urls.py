from django.urls import include, path
from rest_framework.routers import DefaultRouter

from api.views import ThrottledObtainAuthToken
from api.viewsets import (
    AuditLogEntryViewSet,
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
router.register("audit-log", AuditLogEntryViewSet, basename="auditlogentry")

app_name = "api"

urlpatterns = [
    path("v1/", include(router.urls)),
    path("v1/auth-token/", ThrottledObtainAuthToken.as_view(), name="auth-token"),
]
