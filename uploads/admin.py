from django.contrib import admin

from uploads.models import UploadedFile


@admin.register(UploadedFile)
class UploadedFileAdmin(admin.ModelAdmin):
    list_display = ["original_filename", "survey", "size_bytes", "is_duplicate", "uploaded_by", "created_at"]
    list_filter = ["is_duplicate", "survey__name"]
    search_fields = ["original_filename", "sha256"]
    autocomplete_fields = ["survey", "duplicate_of"]
