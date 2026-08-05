"""
Organization-wide capability checks based on accounts.User.role.
Project/site/survey-scoped access is handled in projects.permissions.
"""
from accounts.models import User


def can_create_project(user: User) -> bool:
    return user.is_authenticated and user.role in {User.Role.ADMINISTRATOR, User.Role.PROJECT_MANAGER}


def can_manage_users(user: User) -> bool:
    return user.is_authenticated and user.is_administrator


def can_upload_surveys(user: User) -> bool:
    return user.is_authenticated and user.role in {
        User.Role.ADMINISTRATOR,
        User.Role.PROJECT_MANAGER,
        User.Role.SURVEY_ENGINEER,
    }


def can_approve_surveys(user: User) -> bool:
    return user.is_authenticated and user.role in {User.Role.ADMINISTRATOR, User.Role.PROJECT_MANAGER}
