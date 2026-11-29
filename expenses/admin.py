from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .forms import TravelExpenseAdminForm
from .models import PerDiemSetting, TravelExpense
from .views import create_expense_pdf


@admin.register(PerDiemSetting)
class PerDiemSettingAdmin(admin.ModelAdmin):
    list_display = ('daily_rate', 'lodging_daily_rate')
    fields = ('daily_rate', 'lodging_daily_rate')

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser and not PerDiemSetting.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(TravelExpense)
class TravelExpenseAdmin(admin.ModelAdmin):
    form = TravelExpenseAdminForm
    list_display = (
        'traveler',
        'project_title',
        'destination',
        'start_date',
        'end_date',
        'status',
        'duration_days',
        'per_diem_total',
        'lodging_total',
        'total',
        'pdf_link',
    )
    fields = (
        'traveler',
        'consultant',
        'project_title',
        'mission',
        'destination',
        'start_date',
        'end_date',
        'status',
        'duration_days',
        'per_diem_daily_rate',
        'per_diem_total',
        'lodging_daily_rate',
        'lodging_total',
        'total',
        'reservation_departure_date',
        'reservation_return_date',
        'reservation_carrier',
        'reservation_reference',
        'reservation_price',
        'reservation_details',
        'consultant_comment',
        'ticket_confirmed_at',
    )
    readonly_fields = (
        'duration_days',
        'per_diem_daily_rate',
        'per_diem_total',
        'lodging_daily_rate',
        'lodging_total',
        'total',
        'ticket_confirmed_at',
    )
    date_hierarchy = 'start_date'
    search_fields = ('traveler', 'destination')

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    @admin.display(description=_('PDF'))
    def pdf_link(self, obj):
        url = reverse('admin:expenses_travelexpense_pdf', args=(obj.pk,))
        return format_html('<a href="{}">Télécharger</a>', url)

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                '<path:object_id>/pdf/',
                self.admin_site.admin_view(self.export_pdf),
                name='expenses_travelexpense_pdf',
            ),
        ]
        return custom_urls + urls

    def export_pdf(self, request, object_id):
        if not request.user.is_superuser:
            raise PermissionDenied
        expense = get_object_or_404(TravelExpense, pk=object_id)
        pdf = create_expense_pdf(expense)
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = (
            f'attachment; filename="frais-deplacement-{expense.pk}.pdf"'
        )
        return response
