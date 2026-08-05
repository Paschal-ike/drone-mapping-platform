from django.contrib import admin

from measurements.models import Measurement


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    list_display = ["label", "survey", "measurement_type", "value", "unit", "created_by", "created_at"]
    list_filter = ["measurement_type"]
    autocomplete_fields = ["survey"]
