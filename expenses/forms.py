from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _

from .models import PerDiemSetting, TravelExpense
from .roles import (
    GROUP_CONSULTANT,
    GROUP_TICKET_OFFICER,
    ROLE_ADMIN,
    ROLE_CONSULTANT,
    ROLE_TICKET_OFFICER,
    get_role,
)


class StaffAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'autocomplete': 'username',
            'placeholder': 'Votre nom d’utilisateur',
        })
        self.fields['password'].widget.attrs.update({
            'class': 'form-control',
            'autocomplete': 'current-password',
            'placeholder': 'Votre mot de passe',
        })

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if get_role(user) not in (ROLE_ADMIN, ROLE_CONSULTANT, ROLE_TICKET_OFFICER):
            raise forms.ValidationError(
                _('Ce compte n’a pas accès à l’espace FINETECH.'),
                code='not_staff',
            )


class PerDiemSettingForm(forms.ModelForm):
    class Meta:
        model = PerDiemSetting
        fields = ('daily_rate', 'lodging_daily_rate')
        widgets = {
            'daily_rate': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '1',
                'placeholder': 'Saisir le montant en FCFA',
                'inputmode': 'numeric',
            }),
            'lodging_daily_rate': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '1',
                'inputmode': 'numeric',
            }),
        }


class TravelExpenseForm(forms.ModelForm):
    class Meta:
        model = TravelExpense
        fields = ('project_title', 'mission', 'destination', 'start_date', 'end_date')
        widgets = {
            'project_title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Intitulé du projet',
            }),
            'mission': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Décrivez la mission à effectuer',
            }),
            'destination': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ville ou pays de destination',
            }),
            'start_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'end_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['project_title'].required = True
        self.fields['mission'].required = True

    def clean(self):
        cleaned_data = super().clean()
        if self.instance._state.adding and not PerDiemSetting.objects.filter(pk=1).exists():
            raise forms.ValidationError(
                _('Configurez d’abord le taux journalier dans les paramètres.')
            )
        return cleaned_data


class TravelExpenseAdminForm(TravelExpenseForm):
    class Meta(TravelExpenseForm.Meta):
        fields = (
            'traveler',
            'consultant',
            'project_title',
            'mission',
            'destination',
            'start_date',
            'end_date',
            'status',
            'reservation_departure_date',
            'reservation_return_date',
            'reservation_carrier',
            'reservation_reference',
            'reservation_price',
            'reservation_details',
            'consultant_comment',
        )


class TicketReservationForm(forms.ModelForm):
    class Meta:
        model = TravelExpense
        fields = (
            'reservation_departure_date',
            'reservation_return_date',
            'reservation_carrier',
            'reservation_reference',
            'reservation_price',
            'reservation_details',
        )
        widgets = {
            'reservation_departure_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'reservation_return_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'reservation_carrier': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Compagnie aérienne ou transporteur',
            }),
            'reservation_reference': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Référence de réservation',
            }),
            'reservation_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '1',
                'placeholder': 'Prix du billet en FCFA',
            }),
            'reservation_details': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Informations complémentaires à transmettre au consultant',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in (
            'reservation_departure_date',
            'reservation_return_date',
            'reservation_carrier',
            'reservation_reference',
            'reservation_price',
        ):
            self.fields[field_name].required = True


class ReservationDecisionForm(forms.Form):
    action = forms.ChoiceField(
        label=_('Décision'),
        choices=(
            ('approve', _('Valider cette réservation')),
            ('request_changes', _('Demander une correction')),
        ),
        widget=forms.RadioSelect,
    )
    comment = forms.CharField(
        label=_('Commentaire pour le chargé de billet'),
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Précisez la correction souhaitée, si nécessaire',
        }),
    )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('action') == 'request_changes' and not cleaned_data.get('comment', '').strip():
            self.add_error('comment', _('Indiquez la correction à apporter.'))
        return cleaned_data


class StaffUserForm(forms.ModelForm):
    role = forms.ChoiceField(
        label=_('Rôle dans FINETECH'),
        choices=(
            (ROLE_ADMIN, _('Administrateur')),
            (ROLE_CONSULTANT, _('Consultant / agent')),
            (ROLE_TICKET_OFFICER, _('Chargé de billet')),
        ),
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    password = forms.CharField(
        label=_('Mot de passe'),
        required=False,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'autocomplete': 'new-password',
            'placeholder': 'Obligatoire pour un nouveau compte',
        }),
        help_text=_('Laissez vide pour conserver le mot de passe actuel.'),
    )

    class Meta:
        model = get_user_model()
        fields = ('username', 'first_name', 'last_name', 'email', 'is_active')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'username': _('Nom d’utilisateur'),
            'first_name': _('Prénom'),
            'last_name': _('Nom'),
            'email': _('Adresse e-mail'),
            'is_active': _('Compte actif'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['role'].initial = get_role(self.instance) or ROLE_CONSULTANT

    def clean(self):
        cleaned_data = super().clean()
        if not self.instance.pk and not cleaned_data.get('password'):
            self.add_error('password', _('Un mot de passe est requis pour créer un compte.'))
        return cleaned_data

    def clean_password(self):
        password = self.cleaned_data.get('password')
        if password:
            validate_password(password, self.instance)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        role = self.cleaned_data['role']
        user.is_staff = True
        user.is_superuser = role == ROLE_ADMIN
        if self.cleaned_data.get('password'):
            user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            if role == ROLE_CONSULTANT:
                group_name = GROUP_CONSULTANT
            elif role == ROLE_TICKET_OFFICER:
                group_name = GROUP_TICKET_OFFICER
            else:
                user.groups.clear()
                return user
            group, _ = Group.objects.get_or_create(name=group_name)
            user.groups.set([group])
        return user
