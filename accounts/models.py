from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Role is an organization-wide capability level (what a user is generally
    allowed to do). Which specific projects a Project Manager / Survey
    Engineer / Viewer can actually see is controlled separately by
    projects.ProjectMembership. Administrators bypass membership checks.
    """

    class Role(models.TextChoices):
        ADMINISTRATOR = "administrator", "Administrator"
        PROJECT_MANAGER = "project_manager", "Project Manager"
        SURVEY_ENGINEER = "survey_engineer", "Survey Engineer"
        VIEWER = "viewer", "Viewer"

    role = models.CharField(max_length=32, choices=Role.choices, default=Role.VIEWER)

    @property
    def is_administrator(self) -> bool:
        return self.role == self.Role.ADMINISTRATOR

    @property
    def is_project_manager(self) -> bool:
        return self.role == self.Role.PROJECT_MANAGER

    @property
    def is_survey_engineer(self) -> bool:
        return self.role == self.Role.SURVEY_ENGINEER

    @property
    def is_viewer_role(self) -> bool:
        return self.role == self.Role.VIEWER

    def __str__(self) -> str:
        return self.get_full_name() or self.username
