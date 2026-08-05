from django.contrib import admin

from projects.models import Project, ProjectMembership, Site


class ProjectMembershipInline(admin.TabularInline):
    model = ProjectMembership
    extra = 1
    fk_name = "project"
    autocomplete_fields = ["user"]
    readonly_fields = ["added_by"]


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ["name", "status", "created_by", "created_at"]
    list_filter = ["status"]
    search_fields = ["name"]
    inlines = [ProjectMembershipInline]


@admin.register(ProjectMembership)
class ProjectMembershipAdmin(admin.ModelAdmin):
    list_display = ["project", "user", "added_by", "created_at"]
    autocomplete_fields = ["project", "user"]


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ["name", "project", "location", "created_by", "created_at"]
    list_filter = ["project"]
    search_fields = ["name", "location"]
    autocomplete_fields = ["project"]
