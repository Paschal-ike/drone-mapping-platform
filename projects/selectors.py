from django.db.models import QuerySet

from accounts.models import User
from projects.models import Project, Site


def projects_visible_to(user: User) -> QuerySet[Project]:
    if not user.is_authenticated:
        return Project.objects.none()
    if user.is_administrator:
        return Project.objects.all()
    return Project.objects.filter(memberships__user=user).distinct()


def sites_for_project(project: Project) -> QuerySet[Site]:
    return project.sites.select_related("created_by")


def sites_visible_to(user: User) -> QuerySet[Site]:
    if not user.is_authenticated:
        return Site.objects.none()
    if user.is_administrator:
        return Site.objects.all()
    return Site.objects.filter(project__memberships__user=user).distinct()


def addable_members_for_project(project: Project) -> QuerySet[User]:
    """Users not already members of the project — for the 'add member' form."""
    existing_ids = project.memberships.values_list("user_id", flat=True)
    return User.objects.exclude(id__in=existing_ids).order_by("username")
