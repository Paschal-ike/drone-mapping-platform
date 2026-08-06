from django.db.models import QuerySet

from accounts.models import User
from surveys.models import DroneSurvey
from uploads.models import UploadedFile


def files_for_survey(survey: DroneSurvey) -> QuerySet[UploadedFile]:
    return survey.uploaded_files.select_related("uploaded_by", "duplicate_of").order_by("original_filename")


def files_visible_to(user: User) -> QuerySet[UploadedFile]:
    if not user.is_authenticated:
        return UploadedFile.objects.none()
    if user.is_administrator:
        return UploadedFile.objects.all()
    return UploadedFile.objects.filter(survey__site__project__memberships__user=user).distinct()
