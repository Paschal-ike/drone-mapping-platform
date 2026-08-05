from django.contrib import admin

from audit.models import AuditLogEntry


@admin.register(AuditLogEntry)
class AuditLogEntryAdmin(admin.ModelAdmin):
    list_display = ["created_at", "action", "actor", "description", "project"]
    list_filter = ["action"]
    search_fields = ["description"]
    autocomplete_fields = ["project", "actor"]
    readonly_fields = ["actor", "action", "description", "project", "content_type", "object_id", "created_at", "updated_at"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
