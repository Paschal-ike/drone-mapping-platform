from django import template

register = template.Library()

_STATUS_BADGE_CLASSES = {
    "active": "success",
    "draft": "secondary",
    "uploading": "info",
    "processing": "warning",
    "processed": "info",
    "approved": "success",
    "rejected": "danger",
    "archived": "secondary",
    "failed": "danger",
    "succeeded": "success",
}


@register.filter
def status_badge_class(status: str) -> str:
    """Maps a survey/project/job status string to a Bootstrap badge color."""
    return _STATUS_BADGE_CLASSES.get(status, "light")
