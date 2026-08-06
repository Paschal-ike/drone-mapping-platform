from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from accounts.permissions import can_create_project
from projects import selectors, services
from projects.forms import AddMemberForm, ProjectForm, SiteForm
from projects.models import Project, Site
from projects.permissions import can_edit_project, can_edit_site, can_manage_membership, can_view_project, can_view_site
from surveys import selectors as survey_selectors
from surveys.models import DroneSurvey


@login_required
def dashboard(request):
    projects = selectors.projects_visible_to(request.user)
    sites = selectors.sites_visible_to(request.user)
    surveys = survey_selectors.surveys_visible_to(request.user)
    stats = {
        "project_count": projects.count(),
        "site_count": sites.count(),
        "active_survey_count": surveys.exclude(status=DroneSurvey.Status.ARCHIVED).count(),
        "pending_approval_count": surveys.filter(status=DroneSurvey.Status.PROCESSED).count(),
    }
    recent_surveys = surveys.select_related("site", "site__project").order_by("-updated_at")[:5]
    context = {
        "projects": projects,
        "stats": stats,
        "recent_surveys": recent_surveys,
    }
    return render(request, "projects/dashboard.html", context)


@login_required
def project_list(request):
    projects = selectors.projects_visible_to(request.user)
    context = {"projects": projects, "can_create_project": can_create_project(request.user)}
    return render(request, "projects/project_list.html", context)


@login_required
def project_create(request):
    if request.method == "POST":
        form = ProjectForm(request.POST)
        if form.is_valid():
            project = services.create_project(
                name=form.cleaned_data["name"],
                description=form.cleaned_data["description"],
                created_by=request.user,
            )
            messages.success(request, f"Project “{project.name}” created.")
            return redirect("projects:project_detail", pk=project.pk)
    else:
        form = ProjectForm()
    return render(request, "projects/project_form.html", {"form": form, "is_new": True})


@login_required
def project_detail(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if not can_view_project(request.user, project):
        raise PermissionDenied
    sites = selectors.sites_for_project(project)
    members = project.memberships.select_related("user")
    context = {
        "project": project,
        "sites": sites,
        "members": members,
        "can_edit": can_edit_project(request.user, project),
        "can_manage_membership": can_manage_membership(request.user, project),
        "add_member_form": AddMemberForm(candidates=selectors.addable_members_for_project(project)),
    }
    return render(request, "projects/project_detail.html", context)


@login_required
def project_edit(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if not can_edit_project(request.user, project):
        raise PermissionDenied
    if request.method == "POST":
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            services.update_project(
                project=project,
                name=form.cleaned_data["name"],
                description=form.cleaned_data["description"],
                status=form.cleaned_data["status"],
                actor=request.user,
            )
            messages.success(request, "Project updated.")
            return redirect("projects:project_detail", pk=project.pk)
    else:
        form = ProjectForm(instance=project)
    return render(request, "projects/project_form.html", {"form": form, "is_new": False, "project": project})


@login_required
def project_add_member(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == "POST":
        form = AddMemberForm(request.POST, candidates=selectors.addable_members_for_project(project))
        if form.is_valid():
            services.add_member(project=project, user=form.cleaned_data["user"], actor=request.user)
            messages.success(request, f"{form.cleaned_data['user']} added to the project.")
    return redirect("projects:project_detail", pk=project.pk)


@login_required
def project_remove_member(request, pk, user_id):
    project = get_object_or_404(Project, pk=pk)
    if request.method == "POST":
        member_user = get_object_or_404(project.memberships, user_id=user_id).user
        services.remove_member(project=project, user=member_user, actor=request.user)
        messages.success(request, f"{member_user} removed from the project.")
    return redirect("projects:project_detail", pk=project.pk)


@login_required
def site_create(request, project_pk):
    project = get_object_or_404(Project, pk=project_pk)
    if not can_edit_project(request.user, project):
        raise PermissionDenied
    if request.method == "POST":
        form = SiteForm(request.POST)
        if form.is_valid():
            site = services.create_site(
                project=project,
                name=form.cleaned_data["name"],
                description=form.cleaned_data["description"],
                location=form.cleaned_data["location"],
                latitude=form.cleaned_data["latitude"],
                longitude=form.cleaned_data["longitude"],
                created_by=request.user,
            )
            messages.success(request, f"Site “{site.name}” created.")
            return redirect("projects:site_detail", pk=site.pk)
    else:
        form = SiteForm()
    return render(request, "projects/site_form.html", {"form": form, "is_new": True, "project": project})


@login_required
def site_detail(request, pk):
    site = get_object_or_404(Site, pk=pk)
    if not can_view_site(request.user, site):
        raise PermissionDenied
    surveys = site.surveys.select_related("created_by")
    context = {
        "site": site,
        "surveys": surveys,
        "can_edit": can_edit_site(request.user, site),
    }
    return render(request, "projects/site_detail.html", context)


@login_required
def site_edit(request, pk):
    site = get_object_or_404(Site, pk=pk)
    if not can_edit_site(request.user, site):
        raise PermissionDenied
    if request.method == "POST":
        form = SiteForm(request.POST, instance=site)
        if form.is_valid():
            services.update_site(
                site=site,
                name=form.cleaned_data["name"],
                description=form.cleaned_data["description"],
                location=form.cleaned_data["location"],
                latitude=form.cleaned_data["latitude"],
                longitude=form.cleaned_data["longitude"],
                actor=request.user,
            )
            messages.success(request, "Site updated.")
            return redirect("projects:site_detail", pk=site.pk)
    else:
        form = SiteForm(instance=site)
    return render(request, "projects/site_form.html", {"form": form, "is_new": False, "site": site, "project": site.project})
