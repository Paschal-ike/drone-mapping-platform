from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLogEntry
from audit.services import log_event
from projects.models import Site
from surveys.models import DroneSurvey
from surveys.permissions import can_approve_survey, can_create_survey, can_edit_survey

Status = DroneSurvey.Status

# Which status a survey may move to from its current status. Drives the
# processing pipeline (Phase 5) and approval workflow (Phase 6) — Phase 3
# only exercises DRAFT creation, but the transitions are defined up front
# so later phases have a single source of truth to call into.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    Status.DRAFT: {Status.UPLOADING},
    Status.UPLOADING: {Status.PROCESSING, Status.DRAFT},
    Status.PROCESSING: {Status.PROCESSED, Status.DRAFT, Status.UPLOADING},
    Status.PROCESSED: {Status.APPROVED, Status.REJECTED, Status.PROCESSING},
    Status.REJECTED: {Status.UPLOADING, Status.ARCHIVED},
    Status.APPROVED: {Status.ARCHIVED},
    Status.ARCHIVED: set(),
}


def create_survey(
    *, site: Site, name: str, notes: str, flown_at, drone_model: str = "", pilot: str = "", created_by: User
) -> DroneSurvey:
    if not can_create_survey(created_by, site):
        raise PermissionDenied("You do not have permission to create surveys on this site.")
    survey = DroneSurvey.objects.create(
        site=site,
        name=name,
        notes=notes,
        flown_at=flown_at,
        drone_model=drone_model,
        pilot=pilot,
        created_by=created_by,
        status=Status.DRAFT,
    )
    log_event(
        actor=created_by,
        action=AuditLogEntry.Action.SURVEY_CREATED,
        description=f"Created survey “{survey.name}”.",
        target=survey,
        project=survey.project,
    )
    return survey


def update_survey(
    *, survey: DroneSurvey, name: str, notes: str, flown_at, drone_model: str = "", pilot: str = "", actor: User
) -> DroneSurvey:
    if not can_edit_survey(actor, survey):
        raise PermissionDenied("You do not have permission to edit this survey.")
    survey.name = name
    survey.notes = notes
    survey.flown_at = flown_at
    survey.drone_model = drone_model
    survey.pilot = pilot
    survey.save(update_fields=["name", "notes", "flown_at", "drone_model", "pilot", "updated_at"])
    return survey


def transition_status(*, survey: DroneSurvey, new_status: str, actor: User) -> DroneSurvey:
    if new_status not in ALLOWED_TRANSITIONS.get(survey.status, set()):
        raise ValidationError(f"Cannot move survey from '{survey.status}' to '{new_status}'.")

    if new_status in {Status.APPROVED, Status.REJECTED}:
        allowed = can_approve_survey(actor, survey)
    else:
        allowed = can_edit_survey(actor, survey)
    if not allowed:
        raise PermissionDenied("You do not have permission to change this survey's status.")

    survey.status = new_status
    survey.save(update_fields=["status", "updated_at"])
    return survey


def approve_survey(*, survey: DroneSurvey, actor: User) -> DroneSurvey:
    if not survey.orthomosaic_path and not survey.model_glb_path:
        raise ValidationError("Cannot approve a survey with no processed orthomosaic or model output.")
    survey = transition_status(survey=survey, new_status=Status.APPROVED, actor=actor)
    survey.approved_by = actor
    survey.save(update_fields=["approved_by", "updated_at"])
    log_event(
        actor=actor,
        action=AuditLogEntry.Action.SURVEY_APPROVED,
        description=f"Approved survey “{survey.name}”.",
        target=survey,
        project=survey.project,
    )
    return survey


def reject_survey(*, survey: DroneSurvey, reason: str, actor: User) -> DroneSurvey:
    survey = transition_status(survey=survey, new_status=Status.REJECTED, actor=actor)
    if reason:
        timestamp = timezone.now().strftime("%Y-%m-%d %H:%M")
        entry = f"[Rejected {timestamp} by {actor}]: {reason}"
        survey.notes = f"{survey.notes}\n\n{entry}" if survey.notes else entry
        survey.save(update_fields=["notes", "updated_at"])
    log_event(
        actor=actor,
        action=AuditLogEntry.Action.SURVEY_REJECTED,
        description=f"Rejected survey “{survey.name}”: {reason}",
        target=survey,
        project=survey.project,
    )
    return survey


def archive_survey(*, survey: DroneSurvey, actor: User) -> DroneSurvey:
    survey = transition_status(survey=survey, new_status=Status.ARCHIVED, actor=actor)
    log_event(
        actor=actor,
        action=AuditLogEntry.Action.SURVEY_ARCHIVED,
        description=f"Archived survey “{survey.name}”.",
        target=survey,
        project=survey.project,
    )
    return survey
