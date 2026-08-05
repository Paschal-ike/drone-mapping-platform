from django.core.exceptions import PermissionDenied
from django.db import transaction

from accounts.models import User
from accounts.permissions import can_create_project
from projects.models import Project, ProjectMembership
from projects.permissions import can_manage_membership


@transaction.atomic
def create_project(*, name: str, description: str, created_by: User) -> Project:
    if not can_create_project(created_by):
        raise PermissionDenied("You do not have permission to create projects.")
    project = Project.objects.create(name=name, description=description, created_by=created_by)
    ProjectMembership.objects.create(project=project, user=created_by, added_by=created_by)
    return project


def add_member(*, project: Project, user: User, actor: User) -> ProjectMembership:
    if not can_manage_membership(actor, project):
        raise PermissionDenied("You do not have permission to manage members on this project.")
    membership, _ = ProjectMembership.objects.get_or_create(
        project=project, user=user, defaults={"added_by": actor}
    )
    return membership


def remove_member(*, project: Project, user: User, actor: User) -> None:
    if not can_manage_membership(actor, project):
        raise PermissionDenied("You do not have permission to manage members on this project.")
    ProjectMembership.objects.filter(project=project, user=user).delete()
