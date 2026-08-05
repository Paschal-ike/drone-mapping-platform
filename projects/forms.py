from django import forms
from django.db.models import QuerySet

from accounts.models import User
from projects.models import Project, Site


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["name", "description", "status"]


class SiteForm(forms.ModelForm):
    class Meta:
        model = Site
        fields = ["name", "description", "location", "latitude", "longitude"]


class AddMemberForm(forms.Form):
    user = forms.ModelChoiceField(queryset=User.objects.none(), label="User")

    def __init__(self, *args, candidates: QuerySet[User] | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        if candidates is not None:
            self.fields["user"].queryset = candidates
