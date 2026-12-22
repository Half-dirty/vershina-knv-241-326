from datetime import date
from django import forms
from .models import AscentGroup, Climber, Mountain

DATETIME = forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M')


class MountainForm(forms.ModelForm):
    height = forms.IntegerField(label='Высота, м', min_value=1, max_value=10000, error_messages={'min_value': 'Высота должна быть целым числом от 1 до 10 000 м.', 'max_value': 'Высота должна быть целым числом от 1 до 10 000 м.', 'invalid': 'Высота должна быть целым числом от 1 до 10 000 м.'})

    class Meta:
        model = Mountain
        fields = ['name', 'height', 'country', 'region']


class ClimberForm(forms.ModelForm):
    class Meta:
        model = Climber
        fields = ['full_name', 'address', 'phone']
        widgets = {'phone': forms.TextInput(attrs={'type': 'tel'})}


class GroupForm(forms.ModelForm):
    class Meta:
        model = AscentGroup
        fields = ['name', 'mountain', 'started_at']
        widgets = {'started_at': DATETIME}


class MemberForm(forms.Form):
    climber = forms.ModelChoiceField(label='Альпинист', queryset=Climber.objects.all())


class GroupNoteForm(forms.ModelForm):
    class Meta:
        model = AscentGroup
        fields = ['note']
        widgets = {'note': forms.Textarea(attrs={'rows': 3, 'maxlength': 1000})}


class FinishForm(forms.Form):
    ended_at = forms.DateTimeField(label='Время окончания', widget=DATETIME)


class PeriodForm(forms.Form):
    first = forms.DateField(label='С даты', widget=forms.DateInput(attrs={'type': 'date'}))
    last = forms.DateField(label='По дату включительно', widget=forms.DateInput(attrs={'type': 'date'}))

    def clean(self):
        data = super().clean()
        if data.get('first') and data.get('last') and data['first'] > data['last']:
            raise forms.ValidationError('Начальная дата не может быть позже конечной.')
        if data.get('last') == date.max:
            self.add_error('last', 'Недопустимая конечная дата.')
        return data


class MountainFilter(forms.Form):
    mountain = forms.ModelChoiceField(label='Вершина', queryset=Mountain.objects.all(), required=False)


class ReportFilter(MountainFilter):
    climber = forms.ModelChoiceField(label='Альпинист', queryset=Climber.objects.all(), required=False)
