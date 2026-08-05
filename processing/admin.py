from django.contrib import admin

from processing.models import ProcessingJob, ProcessingLog


class ProcessingLogInline(admin.TabularInline):
    model = ProcessingLog
    extra = 0
    readonly_fields = ["step", "level", "message", "created_at"]
    can_delete = False


@admin.register(ProcessingJob)
class ProcessingJobAdmin(admin.ModelAdmin):
    list_display = ["survey", "status", "current_step", "progress_percent", "triggered_by", "started_at", "finished_at"]
    list_filter = ["status"]
    autocomplete_fields = ["survey", "triggered_by"]
    inlines = [ProcessingLogInline]
