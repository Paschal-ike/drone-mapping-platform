from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from measurements.permissions import can_save_measurement
from measurements.selectors import measurements_for_survey
from measurements.serializers import serialize_measurement
from surveys.models import DroneSurvey
from surveys.permissions import can_view_survey
from viewers.selectors import get_orthomosaic_bounds


@login_required
def viewer_2d(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_view_survey(request.user, survey):
        raise PermissionDenied
    if not survey.orthomosaic_path:
        raise PermissionDenied

    context = {
        "survey": survey,
        "bounds": get_orthomosaic_bounds(survey),
        "orthomosaic_url": reverse("processing:download_orthomosaic", args=[survey.id]),
        "measurements": [serialize_measurement(m) for m in measurements_for_survey(survey)],
        "measurement_list_url": reverse("measurements:measurement_list", args=[survey.id]),
        "measurement_create_url": reverse("measurements:measurement_create", args=[survey.id]),
        "can_save_measurement": can_save_measurement(request.user, survey),
    }
    return render(request, "viewers/viewer_2d.html", context)


@login_required
def viewer_3d(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_view_survey(request.user, survey):
        raise PermissionDenied
    if not survey.model_glb_path:
        raise PermissionDenied

    context = {
        "survey": survey,
        "model_url": reverse("processing:download_model", args=[survey.id]),
    }
    return render(request, "viewers/viewer_3d.html", context)
