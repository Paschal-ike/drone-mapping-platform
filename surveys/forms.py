from django import forms

from surveys.models import DroneSurvey


class DroneSurveyForm(forms.ModelForm):
    class Meta:
        model = DroneSurvey
        fields = ["name", "notes", "flown_at", "drone_model", "pilot"]
        widgets = {
            "flown_at": forms.DateInput(attrs={"type": "date"}),
        }
