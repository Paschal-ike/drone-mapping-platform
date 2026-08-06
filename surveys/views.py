from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from projects.models import Site
from surveys import services
from surveys.forms import DroneSurveyForm
from surveys.models import DroneSurvey
from surveys.permissions import can_approve_survey, can_create_survey, can_edit_survey, can_view_survey


@login_required
def survey_create(request, site_pk):
    site = get_object_or_404(Site, pk=site_pk)
    if not can_create_survey(request.user, site):
        raise PermissionDenied
    if request.method == "POST":
        form = DroneSurveyForm(request.POST)
        if form.is_valid():
            survey = services.create_survey(
                site=site,
                name=form.cleaned_data["name"],
                notes=form.cleaned_data["notes"],
                flown_at=form.cleaned_data["flown_at"],
                drone_model=form.cleaned_data["drone_model"],
                pilot=form.cleaned_data["pilot"],
                created_by=request.user,
            )
            messages.success(request, f"Survey “{survey.name}” created.")
            return redirect("surveys:survey_detail", pk=survey.pk)
    else:
        form = DroneSurveyForm()
    return render(request, "surveys/survey_form.html", {"form": form, "is_new": True, "site": site})


@login_required
def survey_detail(request, pk):
    survey = get_object_or_404(DroneSurvey, pk=pk)
    if not can_view_survey(request.user, survey):
        raise PermissionDenied
    uploaded_files = survey.uploaded_files.all()
    context = {
        "survey": survey,
        "can_edit": can_edit_survey(request.user, survey),
        "can_approve": can_approve_survey(request.user, survey),
        "upload_count": uploaded_files.count(),
        "duplicate_count": uploaded_files.filter(is_duplicate=True).count(),
        "preview_files": uploaded_files.exclude(preview_path="")[:6],
        "has_real_model": uploaded_files.filter(is_model=True).exists(),
    }
    return render(request, "surveys/survey_detail.html", context)


@login_required
def survey_edit(request, pk):
    survey = get_object_or_404(DroneSurvey, pk=pk)
    if not can_edit_survey(request.user, survey):
        raise PermissionDenied
    if request.method == "POST":
        form = DroneSurveyForm(request.POST, instance=survey)
        if form.is_valid():
            services.update_survey(
                survey=survey,
                name=form.cleaned_data["name"],
                notes=form.cleaned_data["notes"],
                flown_at=form.cleaned_data["flown_at"],
                drone_model=form.cleaned_data["drone_model"],
                pilot=form.cleaned_data["pilot"],
                actor=request.user,
            )
            messages.success(request, "Survey updated.")
            return redirect("surveys:survey_detail", pk=survey.pk)
    else:
        form = DroneSurveyForm(instance=survey)
    return render(request, "surveys/survey_form.html", {"form": form, "is_new": False, "survey": survey, "site": survey.site})


@login_required
@require_POST
def survey_approve(request, pk):
    survey = get_object_or_404(DroneSurvey, pk=pk)
    try:
        services.approve_survey(survey=survey, actor=request.user)
    except PermissionDenied as exc:
        messages.error(request, str(exc) or "You do not have permission to do that.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    else:
        messages.success(request, "Survey approved.")
    return redirect("surveys:survey_detail", pk=survey.pk)


@login_required
@require_POST
def survey_reject(request, pk):
    survey = get_object_or_404(DroneSurvey, pk=pk)
    reason = request.POST.get("reason", "").strip()
    try:
        services.reject_survey(survey=survey, reason=reason, actor=request.user)
    except PermissionDenied as exc:
        messages.error(request, str(exc) or "You do not have permission to do that.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    else:
        messages.success(request, "Survey rejected.")
    return redirect("surveys:survey_detail", pk=survey.pk)


@login_required
@require_POST
def survey_archive(request, pk):
    survey = get_object_or_404(DroneSurvey, pk=pk)
    try:
        services.archive_survey(survey=survey, actor=request.user)
    except PermissionDenied as exc:
        messages.error(request, str(exc) or "You do not have permission to do that.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    else:
        messages.success(request, "Survey archived.")
    return redirect("surveys:survey_detail", pk=survey.pk)
