from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from projects.models import Site
from surveys import services
from surveys.forms import DroneSurveyForm
from surveys.models import DroneSurvey
from surveys.permissions import can_create_survey, can_edit_survey, can_view_survey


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
    context = {
        "survey": survey,
        "can_edit": can_edit_survey(request.user, survey),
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
                actor=request.user,
            )
            messages.success(request, "Survey updated.")
            return redirect("surveys:survey_detail", pk=survey.pk)
    else:
        form = DroneSurveyForm(instance=survey)
    return render(request, "surveys/survey_form.html", {"form": form, "is_new": False, "survey": survey, "site": survey.site})
