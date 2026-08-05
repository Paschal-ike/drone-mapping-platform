from django.db.models import QuerySet

from measurements.models import Measurement
from surveys.models import DroneSurvey


def measurements_for_survey(survey: DroneSurvey) -> QuerySet[Measurement]:
    return survey.measurements.select_related("created_by")
