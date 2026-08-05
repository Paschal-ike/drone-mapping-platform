from accounts.models import User
from projects.models import Site
from projects.permissions import can_approve_in_project, can_upload_to_project, can_view_project
from surveys.models import DroneSurvey


def can_view_survey(user: User, survey: DroneSurvey) -> bool:
    return can_view_project(user, survey.project)


def can_create_survey(user: User, site: Site) -> bool:
    return can_upload_to_project(user, site.project)


def can_edit_survey(user: User, survey: DroneSurvey) -> bool:
    return can_upload_to_project(user, survey.project)


def can_approve_survey(user: User, survey: DroneSurvey) -> bool:
    return can_approve_in_project(user, survey.project)
