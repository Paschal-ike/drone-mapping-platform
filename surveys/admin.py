from django.contrib import admin

from surveys.models import DroneSurvey


@admin.register(DroneSurvey)
class DroneSurveyAdmin(admin.ModelAdmin):
    list_display = ["name", "site", "status", "flown_at", "created_by", "created_at"]
    list_filter = ["status"]
    search_fields = ["name"]
    autocomplete_fields = ["site"]
