"""
Object-level access predicates for Project. Combine an org-wide capability
(accounts.permissions) with project scope (ProjectMembership) — used by both
template views and, later, DRF permission classes so the logic lives once.
"""
from accounts.models import User
from accounts.permissions import can_approve_surveys, can_create_project, can_upload_surveys
from projects.models import Project, Site


def is_member(user: User, project: Project) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_administrator:
        return True
    return project.memberships.filter(user=user).exists()


def can_view_project(user: User, project: Project) -> bool:
    return is_member(user, project)


def can_edit_project(user: User, project: Project) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_administrator:
        return True
    return can_create_project(user) and is_member(user, project)


def can_manage_membership(user: User, project: Project) -> bool:
    return can_edit_project(user, project)


def can_upload_to_project(user: User, project: Project) -> bool:
    return can_upload_surveys(user) and is_member(user, project)


def can_approve_in_project(user: User, project: Project) -> bool:
    return can_approve_surveys(user) and is_member(user, project)


def can_view_site(user: User, site: Site) -> bool:
    return can_view_project(user, site.project)


def can_edit_site(user: User, site: Site) -> bool:
    return can_edit_project(user, site.project)
