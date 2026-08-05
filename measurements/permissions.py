from accounts.models import User
from surveys.models import DroneSurvey
from surveys.permissions import can_edit_survey, can_view_survey
from measurements.models import Measurement


def can_view_measurements(user: User, survey: DroneSurvey) -> bool:
    return can_view_survey(user, survey)


def can_save_measurement(user: User, survey: DroneSurvey) -> bool:
    return can_edit_survey(user, survey)


def can_delete_measurement(user: User, measurement: Measurement) -> bool:
    return can_edit_survey(user, measurement.survey)
