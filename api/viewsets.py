from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied as DRFPermissionDenied
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from api.permissions import (
    MeasurementObjectPermission,
    ProjectObjectPermission,
    SiteObjectPermission,
    SurveyObjectPermission,
    UploadedFileObjectPermission,
)
from api.serializers import (
    AuditLogEntrySerializer,
    DroneSurveySerializer,
    MeasurementSerializer,
    ProcessingJobSerializer,
    ProjectSerializer,
    SiteSerializer,
    SurveyRejectSerializer,
    UploadedFileSerializer,
)
from audit import selectors as audit_selectors
from measurements import selectors as measurement_selectors
from measurements import services as measurement_services
from processing.services import start_processing
from projects import selectors as project_selectors
from projects import services as project_services
from surveys import selectors as survey_selectors
from surveys import services as survey_services
from uploads import selectors as upload_selectors


def _translate_django_errors(fn, *args, **kwargs):
    """Services raise django.core.exceptions errors; DRF only auto-translates
    those at the view-dispatch level, not when raised inside an action body
    after other logic has already run — so custom @action methods need this
    explicit bridge to get proper 400/403 responses instead of a 500."""
    try:
        return fn(*args, **kwargs)
    except DjangoPermissionDenied as exc:
        raise DRFPermissionDenied(str(exc) or "You do not have permission to do that.")
    except DjangoValidationError as exc:
        raise DRFValidationError(exc.messages)


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated, ProjectObjectPermission]
    filterset_fields = ["status"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        return project_selectors.projects_visible_to(self.request.user)

    def perform_create(self, serializer):
        project = _translate_django_errors(
            project_services.create_project,
            name=serializer.validated_data["name"],
            description=serializer.validated_data.get("description", ""),
            created_by=self.request.user,
        )
        serializer.instance = project

    def perform_update(self, serializer):
        instance = serializer.instance
        updated = _translate_django_errors(
            project_services.update_project,
            project=instance,
            name=serializer.validated_data.get("name", instance.name),
            description=serializer.validated_data.get("description", instance.description),
            status=serializer.validated_data.get("status", instance.status),
            actor=self.request.user,
        )
        serializer.instance = updated


class SiteViewSet(viewsets.ModelViewSet):
    serializer_class = SiteSerializer
    permission_classes = [IsAuthenticated, SiteObjectPermission]
    filterset_fields = ["project"]
    search_fields = ["name", "location"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        return project_selectors.sites_visible_to(self.request.user)

    def perform_create(self, serializer):
        site = _translate_django_errors(
            project_services.create_site,
            project=serializer.validated_data["project"],
            name=serializer.validated_data["name"],
            description=serializer.validated_data.get("description", ""),
            location=serializer.validated_data.get("location", ""),
            latitude=serializer.validated_data.get("latitude"),
            longitude=serializer.validated_data.get("longitude"),
            created_by=self.request.user,
        )
        serializer.instance = site

    def perform_update(self, serializer):
        instance = serializer.instance
        updated = _translate_django_errors(
            project_services.update_site,
            site=instance,
            name=serializer.validated_data.get("name", instance.name),
            description=serializer.validated_data.get("description", instance.description),
            location=serializer.validated_data.get("location", instance.location),
            latitude=serializer.validated_data.get("latitude", instance.latitude),
            longitude=serializer.validated_data.get("longitude", instance.longitude),
            actor=self.request.user,
        )
        serializer.instance = updated


class DroneSurveyViewSet(viewsets.ModelViewSet):
    serializer_class = DroneSurveySerializer
    permission_classes = [IsAuthenticated, SurveyObjectPermission]
    filterset_fields = ["status", "site"]
    search_fields = ["name", "notes"]
    ordering_fields = ["name", "created_at", "flown_at"]

    def get_queryset(self):
        return survey_selectors.surveys_visible_to(self.request.user).select_related("processing_job")

    def get_throttles(self):
        if self.action == "start_processing_action":
            self.throttle_scope = "processing_retry"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def perform_create(self, serializer):
        survey = _translate_django_errors(
            survey_services.create_survey,
            site=serializer.validated_data["site"],
            name=serializer.validated_data["name"],
            notes=serializer.validated_data.get("notes", ""),
            flown_at=serializer.validated_data.get("flown_at"),
            drone_model=serializer.validated_data.get("drone_model", ""),
            pilot=serializer.validated_data.get("pilot", ""),
            created_by=self.request.user,
        )
        serializer.instance = survey

    def perform_update(self, serializer):
        instance = serializer.instance
        updated = _translate_django_errors(
            survey_services.update_survey,
            survey=instance,
            name=serializer.validated_data.get("name", instance.name),
            notes=serializer.validated_data.get("notes", instance.notes),
            drone_model=serializer.validated_data.get("drone_model", instance.drone_model),
            pilot=serializer.validated_data.get("pilot", instance.pilot),
            flown_at=serializer.validated_data.get("flown_at", instance.flown_at),
            actor=self.request.user,
        )
        serializer.instance = updated

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        survey = self.get_object()
        _translate_django_errors(survey_services.approve_survey, survey=survey, actor=request.user)
        return Response(self.get_serializer(survey).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        survey = self.get_object()
        body = SurveyRejectSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        _translate_django_errors(
            survey_services.reject_survey, survey=survey, reason=body.validated_data["reason"], actor=request.user
        )
        return Response(self.get_serializer(survey).data)

    @action(detail=True, methods=["post"], url_path="start-processing")
    def start_processing_action(self, request, pk=None):
        survey = self.get_object()
        job = _translate_django_errors(start_processing, survey=survey, actor=request.user)
        return Response(ProcessingJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        survey = self.get_object()
        _translate_django_errors(survey_services.archive_survey, survey=survey, actor=request.user)
        return Response(self.get_serializer(survey).data)


class UploadedFileViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only: actual file ingestion is streamed + hashed + validated by
    uploads.services.ingest_file behind the dedicated upload page, not
    reimplemented here for multipart handling.
    """

    serializer_class = UploadedFileSerializer
    permission_classes = [IsAuthenticated, UploadedFileObjectPermission]
    filterset_fields = ["survey", "is_orthomosaic", "is_model", "is_duplicate"]
    search_fields = ["original_filename"]

    def get_queryset(self):
        return upload_selectors.files_visible_to(self.request.user).select_related("uploaded_by")


class MeasurementViewSet(viewsets.ModelViewSet):
    http_method_names = ["get", "post", "delete", "head", "options"]
    serializer_class = MeasurementSerializer
    permission_classes = [IsAuthenticated, MeasurementObjectPermission]
    filterset_fields = ["survey", "measurement_type"]
    search_fields = ["label"]

    def get_queryset(self):
        return measurement_selectors.measurements_visible_to(self.request.user).select_related("created_by")

    def perform_create(self, serializer):
        measurement = _translate_django_errors(
            measurement_services.save_measurement,
            survey=serializer.validated_data["survey"],
            measurement_type=serializer.validated_data["measurement_type"],
            label=serializer.validated_data.get("label", ""),
            geometry=serializer.validated_data["geometry"],
            actor=self.request.user,
        )
        serializer.instance = measurement

    def perform_destroy(self, instance):
        _translate_django_errors(measurement_services.delete_measurement, measurement=instance, actor=self.request.user)


class AuditLogEntryViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only by construction (ReadOnlyModelViewSet exposes no write
    actions) — audit records must not be editable via the API, same as the
    admin site (audit.admin.AuditLogEntryAdmin denies add/change there too)."""

    serializer_class = AuditLogEntrySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["action", "project"]
    search_fields = ["description"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        return audit_selectors.entries_visible_to(self.request.user).select_related("actor", "project", "content_type")
