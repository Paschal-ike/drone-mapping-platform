from django.db.models import QuerySet

from surveys.models import DroneSurvey
from uploads.models import UploadedFile


def files_for_survey(survey: DroneSurvey) -> QuerySet[UploadedFile]:
    return survey.uploaded_files.select_related("uploaded_by", "duplicate_of").order_by("original_filename")
