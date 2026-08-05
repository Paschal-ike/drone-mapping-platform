from django.db.models import QuerySet

from accounts.models import User
from projects.models import Project


def projects_visible_to(user: User) -> QuerySet[Project]:
    if not user.is_authenticated:
        return Project.objects.none()
    if user.is_administrator:
        return Project.objects.all()
    return Project.objects.filter(memberships__user=user).distinct()
