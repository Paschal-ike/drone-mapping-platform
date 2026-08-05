from accounts.models import User
from projects.permissions import can_upload_to_project
from surveys.models import DroneSurvey
from surveys.permissions import can_view_survey


def can_trigger_processing(user: User, survey: DroneSurvey) -> bool:
    return can_upload_to_project(user, survey.project)


def can_view_processing(user: User, survey: DroneSurvey) -> bool:
    return can_view_survey(user, survey)
