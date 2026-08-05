from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from projects.selectors import projects_visible_to


@login_required
def dashboard(request):
    projects = projects_visible_to(request.user)
    return render(request, "projects/dashboard.html", {"projects": projects})
