from django.db.models import QuerySet

from accounts.models import User
from audit.models import AuditLogEntry


def entries_visible_to(user: User) -> QuerySet[AuditLogEntry]:
    """Scoped the same way as everything else — an Administrator sees
    everything, everyone else only entries tied to a project they're a
    member of. Entries with no project (shouldn't normally happen, since
    every logged action currently has one) are Administrator-only."""
    if not user.is_authenticated:
        return AuditLogEntry.objects.none()
    if user.is_administrator:
        return AuditLogEntry.objects.all()
    return AuditLogEntry.objects.filter(project__memberships__user=user).distinct()
