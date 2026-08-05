from accounts.models import User
from projects.permissions import can_upload_to_project
from surveys.models import DroneSurvey
from surveys.permissions import can_view_survey
from uploads.models import UploadedFile


def can_upload_to_survey(user: User, survey: DroneSurvey) -> bool:
    return can_upload_to_project(user, survey.project)


def can_download_file(user: User, uploaded_file: UploadedFile) -> bool:
    return can_view_survey(user, uploaded_file.survey)
