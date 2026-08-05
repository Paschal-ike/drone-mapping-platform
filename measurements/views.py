import json

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_http_methods

from measurements import selectors, services
from measurements.models import Measurement
from measurements.permissions import can_view_measurements
from measurements.serializers import serialize_measurement
from surveys.models import DroneSurvey


@login_required
def measurement_list(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_view_measurements(request.user, survey):
        raise PermissionDenied
    return JsonResponse({"results": [serialize_measurement(m) for m in selectors.measurements_for_survey(survey)]})


@login_required
@require_http_methods(["POST"])
def measurement_create(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    try:
        measurement = services.save_measurement(
            survey=survey,
            measurement_type=payload.get("measurement_type", ""),
            label=payload.get("label", ""),
            geometry=payload.get("geometry"),
            actor=request.user,
        )
    except PermissionDenied as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except ValidationError as exc:
        return JsonResponse({"error": "; ".join(exc.messages)}, status=400)

    return JsonResponse(serialize_measurement(measurement), status=201)


@login_required
@require_http_methods(["DELETE"])
def measurement_delete(request, pk):
    measurement = get_object_or_404(Measurement, pk=pk)
    try:
        services.delete_measurement(measurement=measurement, actor=request.user)
    except PermissionDenied as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    return JsonResponse({"deleted": True})
