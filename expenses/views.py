from io import BytesIO
from functools import wraps
from xml.sax.saxutils import escape

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.views import LoginView, redirect_to_login
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .forms import (
    PerDiemSettingForm,
    ReservationDecisionForm,
    StaffAuthenticationForm,
    StaffUserForm,
    TicketReservationForm,
    TravelExpenseForm,
)
from .models import LODGING_DAILY_RATE, PerDiemSetting, TravelExpense
from .roles import ROLE_ADMIN, ROLE_CONSULTANT, ROLE_TICKET_OFFICER, get_role


def format_fcfa(amount):
    return f'{amount:,.0f}'.replace(',', ' ')


def home(request):
    setting = PerDiemSetting.objects.filter(pk=1).first()
    role = get_role(request.user) if request.user.is_authenticated else None
    login_url = reverse('login')
    return render(request, 'expenses/home.html', {
        'per_diem_setting': setting,
        'per_diem_rate_display': format_fcfa(setting.daily_rate) if setting else None,
        'lodging_daily_rate_display': format_fcfa(
            setting.lodging_daily_rate if setting else LODGING_DAILY_RATE
        ),
        'role': role,
        'can_create_expenses': role in (ROLE_ADMIN, ROLE_CONSULTANT),
        'login_url': login_url,
        'dashboard_url': reverse('dashboard'),
        'settings_url': reverse('per_diem_settings') if role == ROLE_ADMIN else (
            reverse('dashboard') if role else login_url
        ),
        'expense_add_url': reverse('travel_expense_create') if role in (
            ROLE_ADMIN,
            ROLE_CONSULTANT,
        ) else (reverse('dashboard') if role else login_url),
        'expenses_url': reverse('travel_expense_list') if role else login_url,
    })


class StaffLoginView(LoginView):
    template_name = 'expenses/login.html'
    authentication_form = StaffAuthenticationForm
    redirect_authenticated_user = True


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), reverse('login'))
            if request.user.is_superuser or get_role(request.user) in roles:
                return view(request, *args, **kwargs)
            raise PermissionDenied
        return wrapped
    return decorator


@roles_required(ROLE_ADMIN, ROLE_CONSULTANT, ROLE_TICKET_OFFICER)
def dashboard(request):
    setting = PerDiemSetting.objects.filter(pk=1).first()
    role = get_role(request.user)
    if role == ROLE_CONSULTANT:
        expenses = TravelExpense.objects.filter(consultant=request.user)
    elif role == ROLE_TICKET_OFFICER:
        expenses = TravelExpense.objects.exclude(
            status=TravelExpense.Status.TICKET_CONFIRMED,
        )
    else:
        expenses = TravelExpense.objects.all()
    return render(request, 'expenses/dashboard.html', {
        'role': role,
        'per_diem_setting': setting,
        'expense_count': expenses.count(),
        'recent_expenses': expenses[:5],
        'per_diem_rate_display': format_fcfa(setting.daily_rate) if setting else None,
        'lodging_daily_rate_display': format_fcfa(
            setting.lodging_daily_rate if setting else LODGING_DAILY_RATE
        ),
    })


@roles_required(ROLE_ADMIN)
def per_diem_settings(request):
    setting = PerDiemSetting.objects.filter(pk=1).first()
    if request.method == 'POST':
        form = PerDiemSettingForm(request.POST, instance=setting)
        if form.is_valid():
            form.save()
            messages.success(request, 'Le taux journalier du per diem a été enregistré.')
            return redirect('per_diem_settings')
    else:
        form = PerDiemSettingForm(instance=setting)
    return render(request, 'expenses/per_diem_settings.html', {
        'form': form,
        'setting': setting,
        'role': ROLE_ADMIN,
    })


@roles_required(ROLE_CONSULTANT)
def travel_expense_create(request):
    setting = PerDiemSetting.objects.filter(pk=1).first()
    if request.method == 'POST':
        form = TravelExpenseForm(request.POST)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.consultant = request.user
            expense.traveler = request.user.get_full_name() or request.user.get_username()
            expense.save()
            messages.success(request, 'Les frais de déplacement ont été enregistrés.')
            return redirect('travel_expense_list')
    else:
        form = TravelExpenseForm()
    return render(request, 'expenses/travel_expense_form.html', {
        'form': form,
        'per_diem_setting': setting,
        'lodging_daily_rate': setting.lodging_daily_rate if setting else LODGING_DAILY_RATE,
        'per_diem_rate_display': format_fcfa(setting.daily_rate) if setting else None,
        'lodging_daily_rate_display': format_fcfa(
            setting.lodging_daily_rate if setting else LODGING_DAILY_RATE
        ),
        'role': get_role(request.user),
    })


@roles_required(ROLE_ADMIN, ROLE_CONSULTANT, ROLE_TICKET_OFFICER)
def travel_expense_list(request):
    role = get_role(request.user)
    expenses = TravelExpense.objects.all()
    if role == ROLE_CONSULTANT:
        expenses = expenses.filter(consultant=request.user)
    return render(request, 'expenses/travel_expense_list.html', {
        'expenses': expenses,
        'role': role,
    })


@roles_required(ROLE_ADMIN, ROLE_CONSULTANT, ROLE_TICKET_OFFICER)
def travel_expense_detail(request, pk):
    expense = get_object_or_404(TravelExpense, pk=pk)
    role = get_role(request.user)
    if role == ROLE_CONSULTANT and expense.consultant_id != request.user.pk:
        raise PermissionDenied
    return render(request, 'expenses/travel_expense_detail.html', {
        'expense': expense,
        'role': role,
    })


@roles_required(ROLE_ADMIN, ROLE_TICKET_OFFICER)
def ticket_reservation(request, pk):
    expense = get_object_or_404(TravelExpense, pk=pk)
    if expense.status not in (
        TravelExpense.Status.SUBMITTED,
        TravelExpense.Status.CHANGES_REQUESTED,
    ):
        messages.error(request, 'Cette demande n’attend pas de proposition de réservation.')
        return redirect('travel_expense_detail', pk=expense.pk)
    if request.method == 'POST':
        form = TicketReservationForm(request.POST, instance=expense)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.status = TravelExpense.Status.RESERVATION_PROPOSED
            expense.consultant_comment = ''
            expense.save()
            messages.success(request, 'La proposition de réservation a été envoyée au consultant.')
            return redirect('travel_expense_detail', pk=expense.pk)
    else:
        form = TicketReservationForm(instance=expense)
    return render(request, 'expenses/ticket_reservation_form.html', {
        'expense': expense,
        'form': form,
        'role': get_role(request.user),
    })


@roles_required(ROLE_ADMIN, ROLE_CONSULTANT)
def consultant_reservation_decision(request, pk):
    expense = get_object_or_404(TravelExpense, pk=pk)
    role = get_role(request.user)
    if role == ROLE_CONSULTANT and expense.consultant_id != request.user.pk:
        raise PermissionDenied
    if expense.status != TravelExpense.Status.RESERVATION_PROPOSED:
        messages.error(request, 'Aucune proposition de réservation n’attend votre décision.')
        return redirect('travel_expense_detail', pk=expense.pk)
    if request.method == 'POST':
        form = ReservationDecisionForm(request.POST)
        if form.is_valid():
            if form.cleaned_data['action'] == 'approve':
                expense.status = TravelExpense.Status.RESERVATION_APPROVED
                expense.consultant_comment = form.cleaned_data['comment']
                messages.success(request, 'La proposition est validée; le chargé de billet peut confirmer.')
            else:
                expense.status = TravelExpense.Status.CHANGES_REQUESTED
                expense.consultant_comment = form.cleaned_data['comment']
                messages.success(request, 'La correction demandée a été envoyée au chargé de billet.')
            expense.save(update_fields=('status', 'consultant_comment'))
            return redirect('travel_expense_detail', pk=expense.pk)
    else:
        form = ReservationDecisionForm()
    return render(request, 'expenses/reservation_decision_form.html', {
        'expense': expense,
        'form': form,
        'role': role,
    })


@roles_required(ROLE_ADMIN, ROLE_TICKET_OFFICER)
@require_POST
def confirm_ticket(request, pk):
    expense = get_object_or_404(TravelExpense, pk=pk)
    if expense.status != TravelExpense.Status.RESERVATION_APPROVED:
        messages.error(request, 'Le consultant doit valider la proposition avant la confirmation du billet.')
    else:
        expense.status = TravelExpense.Status.TICKET_CONFIRMED
        expense.ticket_confirmed_at = timezone.now()
        expense.save(update_fields=('status', 'ticket_confirmed_at'))
        messages.success(request, 'Le billet est confirmé; le consultant peut consulter les détails.')
    return redirect('travel_expense_detail', pk=expense.pk)


@roles_required(ROLE_ADMIN)
def staff_user_list(request):
    accounts = get_user_model().objects.filter(is_staff=True).order_by('username')
    account_rows = [
        {
            'account': account,
            'role': get_role(account),
            'can_edit': account.pk != request.user.pk,
        }
        for account in accounts
    ]
    return render(request, 'expenses/staff_user_list.html', {
        'accounts': account_rows,
        'role': ROLE_ADMIN,
    })


@roles_required(ROLE_ADMIN)
def staff_user_create(request):
    if request.method == 'POST':
        form = StaffUserForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Le compte FINETECH a été créé.')
            return redirect('staff_user_list')
    else:
        form = StaffUserForm()
    return render(request, 'expenses/staff_user_form.html', {
        'form': form,
        'role': ROLE_ADMIN,
        'page_title': 'Créer un compte',
    })


@roles_required(ROLE_ADMIN)
def staff_user_edit(request, pk):
    account = get_object_or_404(get_user_model(), pk=pk, is_staff=True)
    if account.pk == request.user.pk:
        raise PermissionDenied
    if request.method == 'POST':
        form = StaffUserForm(request.POST, instance=account)
        if form.is_valid():
            form.save()
            messages.success(request, 'Le compte FINETECH a été mis à jour.')
            return redirect('staff_user_list')
    else:
        form = StaffUserForm(instance=account)
    return render(request, 'expenses/staff_user_form.html', {
        'form': form,
        'role': ROLE_ADMIN,
        'page_title': f'Modifier {account.username}',
        'account': account,
    })


@roles_required(ROLE_ADMIN, ROLE_CONSULTANT)
def travel_expense_pdf(request, pk):
    expense = get_object_or_404(TravelExpense, pk=pk)
    role = get_role(request.user)
    if role == ROLE_CONSULTANT and expense.consultant_id != request.user.pk:
        raise PermissionDenied
    pdf = create_expense_pdf(expense)
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="frais-deplacement-{expense.pk}.pdf"'
    return response


def create_expense_pdf(expense):
    if expense.per_diem_daily_rate is None:
        raise ValidationError('Aucun taux per diem n’est associé à cette fiche.')
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        pageCompression=0,
    )
    styles = getSampleStyleSheet()
    content = [
        Paragraph('FICHE DE PER DIEM', styles['Title']),
        Spacer(1, 3 * mm),
        Paragraph(f'<b>Numéro de fiche :</b> {escape(expense.per_diem_number)}', styles['Heading2']),
        Spacer(1, 6 * mm),
    ]
    project_rows = [
        ['Intitulé du projet', escape(expense.project_title or '—')],
        ['Mission', escape(expense.mission or '—')],
        ['Consultant', escape(expense.traveler)],
        ['Destination', escape(expense.destination)],
        [
            'Période du projet',
            f'{expense.start_date:%d/%m/%Y} au {expense.end_date:%d/%m/%Y}',
        ],
        ['Durée comptée', f'{expense.duration_days} jour(s), dates incluses'],
        ['Date de génération', f'{timezone.localdate():%d/%m/%Y}'],
    ]
    project_table = Table(project_rows, colWidths=(48 * mm, 122 * mm))
    project_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#EAF0F6')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#C5D0DB')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
    ]))
    content.extend([project_table, Spacer(1, 8 * mm)])
    rows = [
        ['Nature des frais', 'Calcul', 'Montant (FCFA)'],
        [
            'Per diem',
            f'{expense.duration_days} jours × {format_fcfa(expense.per_diem_daily_rate)} FCFA/jour',
            format_fcfa(expense.per_diem_total),
        ],
        [
            'Hébergement',
            f'{expense.duration_days} jours × {format_fcfa(expense.lodging_daily_rate)} FCFA/jour',
            format_fcfa(expense.lodging_total),
        ],
        ['', 'Total hors billet', format_fcfa(expense.total)],
    ]
    table = Table(rows, colWidths=(40 * mm, 90 * mm, 40 * mm))
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#163B65')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#EAF0F6')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#AAB7C4')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (2, 1), (2, -1), 'RIGHT'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    content.append(table)
    content.append(Spacer(1, 16 * mm))
    signatures = Table([
        [
            Paragraph('<b>Signature du consultant</b><br/><br/><br/>Nom : ____________________', styles['BodyText']),
            Paragraph('<b>Signature de la comptabilité</b><br/><br/><br/>Nom : ____________________', styles['BodyText']),
        ],
    ], colWidths=(85 * mm, 85 * mm), rowHeights=(35 * mm,))
    signatures.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 0.6, colors.HexColor('#AAB7C4')),
        ('INNERGRID', (0, 0), (-1, -1), 0.6, colors.HexColor('#AAB7C4')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
    ]))
    content.append(signatures)
    document.build(content)
    return buffer.getvalue()
