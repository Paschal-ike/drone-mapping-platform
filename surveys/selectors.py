from django.db.models import QuerySet

from accounts.models import User
from surveys.models import DroneSurvey


def surveys_visible_to(user: User) -> QuerySet[DroneSurvey]:
    if not user.is_authenticated:
        return DroneSurvey.objects.none()
    if user.is_administrator:
        return DroneSurvey.objects.all()
    return DroneSurvey.objects.filter(site__project__memberships__user=user).distinct()
