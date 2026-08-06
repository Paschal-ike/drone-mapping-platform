"""
DRF permission classes are thin wrappers around the same predicate
functions used by the template views — object-level authorization logic
lives exactly once, in each domain app's permissions.py.
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from measurements.permissions import can_delete_measurement, can_view_measurements
from projects.permissions import can_edit_project, can_edit_site, can_view_project, can_view_site
from surveys.permissions import can_edit_survey, can_view_survey
from uploads.permissions import can_download_file


class ProjectObjectPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return can_view_project(request.user, obj)
        return can_edit_project(request.user, obj)


class SiteObjectPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return can_view_site(request.user, obj)
        return can_edit_site(request.user, obj)


class SurveyObjectPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return can_view_survey(request.user, obj)
        return can_edit_survey(request.user, obj)


class UploadedFileObjectPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return can_download_file(request.user, obj)
        return can_download_file(request.user, obj)


class MeasurementObjectPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return can_view_measurements(request.user, obj.survey)
        return can_delete_measurement(request.user, obj)
