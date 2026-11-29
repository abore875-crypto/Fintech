from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


LODGING_DAILY_RATE = Decimal('25000')


class PerDiemSetting(models.Model):
    daily_rate = models.DecimalField(
        _('Taux journalier du per diem (FCFA)'),
        max_digits=12,
        decimal_places=0,
        validators=[MinValueValidator(0)],
    )
    lodging_daily_rate = models.DecimalField(
        _('Taux journalier de l’hébergement (FCFA)'),
        max_digits=12,
        decimal_places=0,
        default=LODGING_DAILY_RATE,
        validators=[MinValueValidator(0)],
    )

    class Meta:
        verbose_name = 'Paramètres'
        verbose_name_plural = 'Paramètres'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f'Per diem : {self.daily_rate} FCFA/jour'


class TravelExpense(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = 'submitted', _('Demande envoyée')
        RESERVATION_PROPOSED = 'reservation_proposed', _('Réservation proposée')
        CHANGES_REQUESTED = 'changes_requested', _('Correction demandée')
        RESERVATION_APPROVED = 'reservation_approved', _('Réservation validée')
        TICKET_CONFIRMED = 'ticket_confirmed', _('Billet confirmé')

    consultant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('Consultant'),
        related_name='travel_expenses',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    traveler = models.CharField('Voyageur', max_length=150)
    project_title = models.CharField('Intitulé du projet', max_length=200, blank=True)
    mission = models.TextField('Mission', blank=True)
    destination = models.CharField('Destination', max_length=150)
    start_date = models.DateField('Date de début')
    end_date = models.DateField('Date de fin')
    status = models.CharField(
        _('État de la demande'),
        max_length=30,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    per_diem_daily_rate = models.DecimalField(
        'Taux per diem appliqué (FCFA/jour)',
        max_digits=12,
        decimal_places=0,
        blank=True,
        null=True,
        editable=False,
    )
    lodging_daily_rate = models.DecimalField(
        'Taux hébergement appliqué (FCFA/jour)',
        max_digits=12,
        decimal_places=0,
        default=LODGING_DAILY_RATE,
        editable=False,
    )
    reservation_departure_date = models.DateField(
        _('Date de départ du billet'),
        blank=True,
        null=True,
    )
    reservation_return_date = models.DateField(
        _('Date de retour du billet'),
        blank=True,
        null=True,
    )
    reservation_carrier = models.CharField(_('Compagnie'), max_length=120, blank=True)
    reservation_reference = models.CharField(_('Référence de réservation'), max_length=120, blank=True)
    reservation_price = models.DecimalField(
        _('Prix du billet réservé (FCFA)'),
        max_digits=12,
        decimal_places=0,
        blank=True,
        null=True,
        validators=[MinValueValidator(0)],
    )
    reservation_details = models.TextField(_('Détails de la proposition'), blank=True)
    consultant_comment = models.TextField(_('Commentaire du consultant'), blank=True)
    ticket_confirmed_at = models.DateTimeField(_('Billet confirmé le'), blank=True, null=True)
    created_at = models.DateTimeField('Créé le', auto_now_add=True)

    class Meta:
        verbose_name = 'Frais de déplacement'
        verbose_name_plural = 'Frais de déplacement'
        ordering = ('-start_date', '-pk')

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({
                'end_date': _('La date de fin doit être égale ou postérieure à la date de début.')
            })
        if (
            self.reservation_departure_date
            and self.reservation_return_date
            and self.reservation_return_date < self.reservation_departure_date
        ):
            raise ValidationError({
                'reservation_return_date': _(
                    'La date de retour du billet doit être égale ou postérieure à la date de départ.'
                )
            })

    def save(self, *args, **kwargs):
        if self._state.adding:
            setting = PerDiemSetting.objects.filter(pk=1).first()
            if setting is None:
                raise ValidationError(
                    _('Renseignez le taux journalier dans Paramètres avant de créer des frais.')
                )
            self.per_diem_daily_rate = setting.daily_rate
            self.lodging_daily_rate = setting.lodging_daily_rate
        super().save(*args, **kwargs)

    @property
    def duration_days(self):
        if not self.start_date or not self.end_date:
            return 0
        return (self.end_date - self.start_date).days + 1

    @property
    def per_diem_total(self):
        if self.per_diem_daily_rate is None:
            return Decimal('0')
        return self.per_diem_daily_rate * self.duration_days

    @property
    def lodging_total(self):
        return self.lodging_daily_rate * self.duration_days

    @property
    def total(self):
        return self.per_diem_total + self.lodging_total

    @property
    def per_diem_number(self):
        if not self.pk:
            return ''
        year = timezone.localtime(self.created_at).year if self.created_at else timezone.localdate().year
        return f'PD-{year}-{self.pk:05d}'

    def __str__(self):
        title = self.project_title or self.destination
        return f'{self.traveler} — {title} ({self.start_date})'
