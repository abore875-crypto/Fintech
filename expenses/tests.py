from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import PerDiemSetting, TravelExpense
from .roles import GROUP_CONSULTANT, GROUP_TICKET_OFFICER, ROLE_CONSULTANT, ROLE_TICKET_OFFICER
from .views import create_expense_pdf


class TravelExpenseTests(TestCase):
    def setUp(self):
        PerDiemSetting.objects.create(daily_rate=Decimal('15000'))

    def create_expense(self, **overrides):
        fields = {
            'traveler': 'Awa Diallo',
            'destination': 'Dakar',
            'start_date': date(2026, 9, 10),
            'end_date': date(2026, 9, 14),
        }
        fields.update(overrides)
        return TravelExpense.objects.create(**fields)

    def test_inclusive_duration_and_totals(self):
        expense = self.create_expense()

        self.assertEqual(expense.duration_days, 5)
        self.assertEqual(expense.per_diem_total, Decimal('75000'))
        self.assertEqual(expense.lodging_daily_rate, Decimal('25000'))
        self.assertEqual(expense.lodging_total, Decimal('125000'))
        self.assertEqual(expense.total, Decimal('200000'))

    def test_per_diem_rate_is_snapshotted_when_expense_is_created(self):
        expense = self.create_expense()
        PerDiemSetting.objects.filter(pk=1).update(daily_rate=Decimal('20000'))
        expense.refresh_from_db()

        self.assertEqual(expense.per_diem_daily_rate, Decimal('15000'))
        self.assertEqual(expense.per_diem_total, Decimal('75000'))

    def test_expense_requires_a_configured_per_diem_rate(self):
        PerDiemSetting.objects.all().delete()
        expense = TravelExpense(
            traveler='Awa Diallo',
            destination='Dakar',
            start_date=date(2026, 9, 10),
            end_date=date(2026, 9, 14),
        )

        with self.assertRaises(ValidationError):
            expense.save()

    def test_end_date_cannot_precede_start_date(self):
        expense = TravelExpense(
            traveler='Awa Diallo',
            destination='Dakar',
            start_date=date(2026, 9, 14),
            end_date=date(2026, 9, 10),
        )

        with self.assertRaises(ValidationError):
            expense.full_clean()

    def test_admin_pdf_download_is_staff_protected_and_returns_pdf(self):
        expense = self.create_expense()
        user = get_user_model().objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='test-password',
        )
        self.client.force_login(user)

        response = self.client.get(
            reverse('admin:expenses_travelexpense_pdf', args=(expense.pk,))
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_pdf_shows_the_applied_per_diem_and_lodging_rates(self):
        expense = self.create_expense()

        pdf = create_expense_pdf(expense)

        self.assertIn(b'15 000 FCFA/jour', pdf)
        self.assertIn(b'25 000 FCFA/jour', pdf)


class PerDiemSettingTests(TestCase):
    def test_rate_has_no_implicit_default(self):
        per_diem_field = PerDiemSetting._meta.get_field('daily_rate')
        lodging_field = PerDiemSetting._meta.get_field('lodging_daily_rate')

        self.assertFalse(per_diem_field.has_default())
        self.assertEqual(lodging_field.get_default(), Decimal('25000'))

    def test_homepage_explains_the_workflow_and_links_to_admin_actions(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Comment ça marche ?')
        self.assertContains(response, 'Aucun montant n’est prérempli.')
        self.assertContains(response, reverse('login'))
        self.assertNotContains(response, reverse('admin:index'))
        self.assertNotContains(response, '15 000 FCFA')

    def test_homepage_shows_configured_rate_and_expense_action(self):
        PerDiemSetting.objects.create(daily_rate=Decimal('18000'))

        response = self.client.get(reverse('home'))

        self.assertContains(response, '18 000')
        self.assertContains(response, reverse('login'))


class StaffWorkflowTests(TestCase):
    def setUp(self):
        PerDiemSetting.objects.create(daily_rate=Decimal('12000'))
        self.consultant_group = Group.objects.create(name=GROUP_CONSULTANT)
        self.ticket_group = Group.objects.create(name=GROUP_TICKET_OFFICER)
        self.consultant = get_user_model().objects.create_user(
            username='consultant',
            password='Secure-test-password-2026',
            is_staff=True,
        )
        self.consultant.groups.add(self.consultant_group)
        self.ticket_officer = get_user_model().objects.create_user(
            username='billet',
            password='Secure-test-password-2026',
            is_staff=True,
        )
        self.ticket_officer.groups.add(self.ticket_group)
        self.admin = get_user_model().objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='Secure-test-password-2026',
        )

    def create_expense(self, consultant=None, **overrides):
        fields = {
            'traveler': consultant.get_full_name() or consultant.username if consultant else 'Awa Diallo',
            'consultant': consultant,
            'project_title': 'Projet pilote',
            'mission': 'Formation des équipes',
            'destination': 'Dakar',
            'start_date': date(2026, 9, 10),
            'end_date': date(2026, 9, 14),
        }
        fields.update(overrides)
        return TravelExpense.objects.create(**fields)

    def test_consultant_login_uses_the_fintech_form_and_redirects_to_dashboard(self):
        response = self.client.get(reverse('login'))

        self.assertContains(response, 'Accéder à votre espace')
        self.assertNotContains(response, 'Administration de Django')

        response = self.client.post(reverse('login'), {
            'username': 'consultant',
            'password': 'Secure-test-password-2026',
        })

        self.assertRedirects(response, reverse('dashboard'))
        self.assertEqual(int(self.client.session['_auth_user_id']), self.consultant.pk)

    def test_user_without_a_finetech_role_cannot_log_in(self):
        get_user_model().objects.create_user(
            username='ordinary',
            password='Secure-test-password-2026',
            is_staff=True,
        )

        response = self.client.post(reverse('login'), {
            'username': 'ordinary',
            'password': 'Secure-test-password-2026',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ce compte n’a pas accès à l’espace FINETECH.')

    def test_private_pages_require_login(self):
        response = self.client.get(reverse('dashboard'))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("dashboard")}',
        )

    def test_only_admin_can_update_the_per_diem_rate(self):
        self.client.force_login(self.consultant)

        response = self.client.post(reverse('per_diem_settings'), {
            'daily_rate': '18000',
            'lodging_daily_rate': '30000',
        })

        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.admin)
        response = self.client.post(reverse('per_diem_settings'), {
            'daily_rate': '18000',
            'lodging_daily_rate': '30000',
        })

        self.assertRedirects(response, reverse('per_diem_settings'))
        setting = PerDiemSetting.objects.get(pk=1)
        self.assertEqual(setting.daily_rate, Decimal('18000'))
        self.assertEqual(setting.lodging_daily_rate, Decimal('30000'))

    def test_new_missions_snapshot_the_admin_configured_lodging_rate(self):
        PerDiemSetting.objects.filter(pk=1).update(lodging_daily_rate=Decimal('30000'))
        expense = self.create_expense()

        self.assertEqual(expense.lodging_daily_rate, Decimal('30000'))
        self.assertEqual(expense.lodging_total, Decimal('150000'))
        self.assertEqual(expense.total, Decimal('210000'))

        PerDiemSetting.objects.filter(pk=1).update(lodging_daily_rate=Decimal('35000'))
        expense.refresh_from_db()
        self.assertEqual(expense.lodging_daily_rate, Decimal('30000'))

    def test_expense_form_shows_admin_configured_lodging_rate_and_preview(self):
        PerDiemSetting.objects.filter(pk=1).update(lodging_daily_rate=Decimal('30000'))
        self.client.force_login(self.consultant)

        response = self.client.get(reverse('travel_expense_create'))

        self.assertContains(response, 'Hébergement (30 000 FCFA × jours)')
        self.assertContains(response, 'data-lodging-rate="30000"')
        self.assertContains(response, 'expenses/expense_form.js')

    def test_pdf_uses_the_lodging_rate_saved_for_that_mission(self):
        PerDiemSetting.objects.filter(pk=1).update(lodging_daily_rate=Decimal('30000'))
        expense = self.create_expense()

        pdf = create_expense_pdf(expense)

        self.assertIn(b'30 000 FCFA/jour', pdf)

    def test_negative_lodging_rate_is_rejected_by_admin_settings_form(self):
        self.client.force_login(self.admin)

        response = self.client.post(reverse('per_diem_settings'), {
            'daily_rate': '12000',
            'lodging_daily_rate': '-1',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            PerDiemSetting.objects.get(pk=1).lodging_daily_rate,
            Decimal('25000'),
        )

    def test_consultant_creates_own_project_request_and_downloads_pdf(self):
        self.client.force_login(self.consultant)

        response = self.client.post(reverse('travel_expense_create'), {
            'project_title': 'Projet pilote',
            'mission': 'Formation des équipes',
            'destination': 'Dakar',
            'start_date': '2026-09-10',
            'end_date': '2026-09-14',
        })

        expense = TravelExpense.objects.get()
        self.assertRedirects(response, reverse('travel_expense_list'))
        self.assertEqual(expense.consultant, self.consultant)
        self.assertEqual(expense.duration_days, 5)
        self.assertEqual(expense.per_diem_daily_rate, Decimal('12000'))
        self.assertEqual(expense.status, TravelExpense.Status.SUBMITTED)
        self.assertEqual(expense.per_diem_number, f'PD-{expense.created_at.year}-{expense.pk:05d}')

        response = self.client.get(reverse('travel_expense_pdf', args=(expense.pk,)))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

        pdf = create_expense_pdf(expense)
        self.assertIn(expense.per_diem_number.encode(), pdf)
        self.assertIn(b'Projet pilote', pdf)
        self.assertIn(b'Date de g', pdf)
        self.assertIn(b'60 000', pdf)
        self.assertIn(b'Signature du consultant', pdf)
        self.assertIn(b'Signature de la comptabilit', pdf)

    def test_role_specific_dashboards_and_forms_are_rendered(self):
        self.client.force_login(self.consultant)
        self.assertContains(self.client.get(reverse('dashboard')), 'ESPACE CONSULTANT')
        self.assertContains(self.client.get(reverse('travel_expense_create')), 'Intitulé du projet')

        expense = self.create_expense(consultant=self.consultant)
        self.client.force_login(self.ticket_officer)
        self.assertContains(self.client.get(reverse('dashboard')), 'ESPACE CHARGÉ DE BILLET')
        self.assertContains(
            self.client.get(reverse('ticket_reservation', args=(expense.pk,))),
            'Préparer la réservation',
        )

        self.client.force_login(self.consultant)
        expense.status = TravelExpense.Status.RESERVATION_PROPOSED
        expense.reservation_departure_date = date(2026, 9, 9)
        expense.reservation_return_date = date(2026, 9, 15)
        expense.reservation_carrier = 'Air Test'
        expense.reservation_reference = 'REF-001'
        expense.reservation_price = Decimal('350000')
        expense.save()
        self.assertContains(
            self.client.get(reverse('consultant_reservation_decision', args=(expense.pk,))),
            'Vérifier la proposition',
        )

        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('dashboard')), 'ESPACE ADMINISTRATEUR')
        self.assertContains(self.client.get(reverse('staff_user_create')), 'Créer un compte')

    def test_invalid_ticket_date_order_is_rejected(self):
        expense = self.create_expense(consultant=self.consultant)
        self.client.force_login(self.ticket_officer)

        response = self.client.post(
            reverse('ticket_reservation', args=(expense.pk,)),
            {
                'reservation_departure_date': '2026-09-16',
                'reservation_return_date': '2026-09-15',
                'reservation_carrier': 'Air Test',
                'reservation_reference': 'REF-001',
                'reservation_price': '350000',
                'reservation_details': '',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'La date de retour du billet doit être égale ou postérieure')

    def test_consultant_cannot_view_another_consultants_request(self):
        other = get_user_model().objects.create_user(
            username='another-consultant',
            password='Secure-test-password-2026',
            is_staff=True,
        )
        other.groups.add(self.consultant_group)
        expense = self.create_expense(consultant=other)
        self.client.force_login(self.consultant)

        response = self.client.get(reverse('travel_expense_detail', args=(expense.pk,)))

        self.assertEqual(response.status_code, 403)

    def test_booking_proposal_correction_approval_and_confirmation(self):
        self.client.force_login(self.consultant)
        self.client.post(reverse('travel_expense_create'), {
            'project_title': 'Projet pilote',
            'mission': 'Formation des équipes',
            'destination': 'Dakar',
            'start_date': '2026-09-10',
            'end_date': '2026-09-14',
        })
        expense = TravelExpense.objects.get()

        self.client.force_login(self.ticket_officer)
        proposal = {
            'reservation_departure_date': '2026-09-09',
            'reservation_return_date': '2026-09-15',
            'reservation_carrier': 'Air Test',
            'reservation_reference': 'REF-001',
            'reservation_price': '350000',
            'reservation_details': 'Vol direct',
        }
        response = self.client.post(
            reverse('ticket_reservation', args=(expense.pk,)),
            proposal,
        )
        self.assertRedirects(response, reverse('travel_expense_detail', args=(expense.pk,)))
        expense.refresh_from_db()
        self.assertEqual(expense.status, TravelExpense.Status.RESERVATION_PROPOSED)
        self.assertEqual(expense.total, Decimal('185000'))
        self.assertEqual(expense.reservation_price, Decimal('350000'))

        self.client.force_login(self.consultant)
        response = self.client.post(
            reverse('consultant_reservation_decision', args=(expense.pk,)),
            {'action': 'request_changes', 'comment': 'Merci de proposer un autre horaire.'},
        )
        self.assertRedirects(response, reverse('travel_expense_detail', args=(expense.pk,)))
        expense.refresh_from_db()
        self.assertEqual(expense.status, TravelExpense.Status.CHANGES_REQUESTED)

        self.client.force_login(self.ticket_officer)
        proposal['reservation_reference'] = 'REF-002'
        response = self.client.post(
            reverse('ticket_reservation', args=(expense.pk,)),
            proposal,
        )
        self.assertRedirects(response, reverse('travel_expense_detail', args=(expense.pk,)))
        self.client.force_login(self.consultant)
        self.client.post(
            reverse('consultant_reservation_decision', args=(expense.pk,)),
            {'action': 'approve', 'comment': ''},
        )
        expense.refresh_from_db()
        self.assertEqual(expense.status, TravelExpense.Status.RESERVATION_APPROVED)

        self.client.force_login(self.ticket_officer)
        response = self.client.post(reverse('confirm_ticket', args=(expense.pk,)))

        self.assertRedirects(response, reverse('travel_expense_detail', args=(expense.pk,)))
        expense.refresh_from_db()
        self.assertEqual(expense.status, TravelExpense.Status.TICKET_CONFIRMED)
        self.assertIsNotNone(expense.ticket_confirmed_at)

    def test_ticket_officer_cannot_change_per_diem_or_manage_accounts(self):
        self.client.force_login(self.ticket_officer)

        settings_response = self.client.get(reverse('per_diem_settings'))
        accounts_response = self.client.get(reverse('staff_user_list'))

        self.assertEqual(settings_response.status_code, 403)
        self.assertEqual(accounts_response.status_code, 403)

    def test_admin_can_create_account_with_consultant_role(self):
        self.client.force_login(self.admin)

        response = self.client.post(reverse('staff_user_create'), {
            'username': 'new-consultant',
            'first_name': 'Awa',
            'last_name': 'Diallo',
            'email': 'awa@example.com',
            'is_active': 'on',
            'role': ROLE_CONSULTANT,
            'password': 'Distinct-Horse-Window-9173!',
        })

        user = get_user_model().objects.get(username='new-consultant')
        self.assertRedirects(response, reverse('staff_user_list'))
        self.assertTrue(user.is_staff)
        self.assertTrue(user.check_password('Distinct-Horse-Window-9173!'))
        self.assertTrue(user.groups.filter(name=GROUP_CONSULTANT).exists())

    def test_proposal_requires_a_correction_comment(self):
        expense = self.create_expense(consultant=self.consultant)
        expense.status = TravelExpense.Status.RESERVATION_PROPOSED
        expense.save(update_fields=('status',))
        self.client.force_login(self.consultant)

        response = self.client.post(
            reverse('consultant_reservation_decision', args=(expense.pk,)),
            {'action': 'request_changes', 'comment': ''},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Indiquez la correction à apporter.')
