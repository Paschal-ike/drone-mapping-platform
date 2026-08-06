from django.db.models import QuerySet

from accounts.models import User
from measurements.models import Measurement
from surveys.models import DroneSurvey


def measurements_for_survey(survey: DroneSurvey) -> QuerySet[Measurement]:
    return survey.measurements.select_related("created_by")


def measurements_visible_to(user: User) -> QuerySet[Measurement]:
    if not user.is_authenticated:
        return Measurement.objects.none()
    if user.is_administrator:
        return Measurement.objects.all()
    return Measurement.objects.filter(survey__site__project__memberships__user=user).distinct()
