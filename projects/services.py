from django.core.exceptions import PermissionDenied
from django.db import transaction

from accounts.models import User
from accounts.permissions import can_create_project
from projects.models import Project, ProjectMembership, Site
from projects.permissions import can_edit_project, can_manage_membership


@transaction.atomic
def create_project(*, name: str, description: str, created_by: User) -> Project:
    if not can_create_project(created_by):
        raise PermissionDenied("You do not have permission to create projects.")
    project = Project.objects.create(name=name, description=description, created_by=created_by)
    ProjectMembership.objects.create(project=project, user=created_by, added_by=created_by)
    return project


def update_project(*, project: Project, name: str, description: str, status: str, actor: User) -> Project:
    if not can_edit_project(actor, project):
        raise PermissionDenied("You do not have permission to edit this project.")
    project.name = name
    project.description = description
    project.status = status
    project.save(update_fields=["name", "description", "status", "updated_at"])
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


def create_site(
    *,
    project: Project,
    name: str,
    description: str,
    location: str,
    latitude,
    longitude,
    created_by: User,
) -> Site:
    if not can_edit_project(created_by, project):
        raise PermissionDenied("You do not have permission to add sites to this project.")
    return Site.objects.create(
        project=project,
        name=name,
        description=description,
        location=location,
        latitude=latitude,
        longitude=longitude,
        created_by=created_by,
    )


def update_site(*, site: Site, name: str, description: str, location: str, latitude, longitude, actor: User) -> Site:
    if not can_edit_project(actor, site.project):
        raise PermissionDenied("You do not have permission to edit this site.")
    site.name = name
    site.description = description
    site.location = location
    site.latitude = latitude
    site.longitude = longitude
    site.save(update_fields=["name", "description", "location", "latitude", "longitude", "updated_at"])
    return site
