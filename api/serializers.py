from rest_framework import serializers

from audit.models import AuditLogEntry
from measurements.models import Measurement
from processing.models import ProcessingJob
from projects.models import Project, Site
from surveys.models import DroneSurvey
from uploads.models import UploadedFile


class ProjectSerializer(serializers.ModelSerializer):
    created_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Project
        fields = ["id", "name", "description", "status", "created_by", "created_at", "updated_at"]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]


class SiteSerializer(serializers.ModelSerializer):
    created_by = serializers.StringRelatedField(read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)

    class Meta:
        model = Site
        fields = [
            "id", "project", "project_name", "name", "description", "location",
            "latitude", "longitude", "created_by", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]


class ProcessingJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcessingJob
        fields = ["status", "current_step", "progress_percent", "error_message", "started_at", "finished_at"]


class DroneSurveySerializer(serializers.ModelSerializer):
    created_by = serializers.StringRelatedField(read_only=True)
    approved_by = serializers.StringRelatedField(read_only=True)
    site_name = serializers.CharField(source="site.name", read_only=True)
    project = serializers.IntegerField(source="site.project_id", read_only=True)
    processing_job = ProcessingJobSerializer(read_only=True)
    orthomosaic_url = serializers.SerializerMethodField()
    model_url = serializers.SerializerMethodField()

    class Meta:
        model = DroneSurvey
        fields = [
            "id", "site", "site_name", "project", "name", "notes", "status", "flown_at",
            "drone_model", "pilot", "coordinate_reference_system",
            "orthomosaic_bounds", "orthomosaic_url", "model_url", "processing_job",
            "created_by", "approved_by", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "coordinate_reference_system", "orthomosaic_bounds", "orthomosaic_url", "model_url",
            "processing_job", "created_by", "approved_by", "created_at", "updated_at",
        ]

    def get_orthomosaic_url(self, obj) -> str | None:
        if not obj.orthomosaic_path:
            return None
        return self.context["request"].build_absolute_uri(
            f"/processing/surveys/{obj.id}/orthomosaic/"
        )

    def get_model_url(self, obj) -> str | None:
        if not obj.model_glb_path:
            return None
        return self.context["request"].build_absolute_uri(f"/processing/surveys/{obj.id}/model/")


class SurveyRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, allow_blank=False)


class UploadedFileSerializer(serializers.ModelSerializer):
    uploaded_by = serializers.StringRelatedField(read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = UploadedFile
        fields = [
            "id", "survey", "original_filename", "size_bytes", "sha256", "content_type",
            "is_duplicate", "duplicate_of", "is_orthomosaic", "is_model", "download_url",
            "uploaded_by", "created_at",
        ]
        read_only_fields = fields

    def get_download_url(self, obj) -> str:
        return self.context["request"].build_absolute_uri(f"/uploads/files/{obj.id}/download/")


class MeasurementSerializer(serializers.ModelSerializer):
    created_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Measurement
        fields = [
            "id", "survey", "measurement_type", "label", "geometry", "value", "unit",
            "created_by", "created_at",
        ]
        read_only_fields = ["id", "value", "unit", "created_by", "created_at"]


class AuditLogEntrySerializer(serializers.ModelSerializer):
    actor = serializers.StringRelatedField(read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    target_type = serializers.CharField(source="content_type.model", read_only=True)

    class Meta:
        model = AuditLogEntry
        fields = [
            "id", "action", "description", "actor", "project", "project_name",
            "target_type", "object_id", "created_at",
        ]
        read_only_fields = fields
