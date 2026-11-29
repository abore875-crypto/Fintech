"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import path
from expenses.views import (
    StaffLoginView,
    dashboard,
    confirm_ticket,
    consultant_reservation_decision,
    home,
    per_diem_settings,
    staff_user_create,
    staff_user_edit,
    staff_user_list,
    ticket_reservation,
    travel_expense_create,
    travel_expense_detail,
    travel_expense_list,
    travel_expense_pdf,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', home, name='home'),
    path('connexion/', StaffLoginView.as_view(), name='login'),
    path('deconnexion/', LogoutView.as_view(), name='logout'),
    path('espace/', dashboard, name='dashboard'),
    path('espace/parametres/per-diem/', per_diem_settings, name='per_diem_settings'),
    path('espace/frais/nouveau/', travel_expense_create, name='travel_expense_create'),
    path('espace/frais/', travel_expense_list, name='travel_expense_list'),
    path('espace/frais/<int:pk>/', travel_expense_detail, name='travel_expense_detail'),
    path('espace/frais/<int:pk>/pdf/', travel_expense_pdf, name='travel_expense_pdf'),
    path('espace/frais/<int:pk>/reservation/', ticket_reservation, name='ticket_reservation'),
    path(
        'espace/frais/<int:pk>/decision/',
        consultant_reservation_decision,
        name='consultant_reservation_decision',
    ),
    path('espace/frais/<int:pk>/confirmer-billet/', confirm_ticket, name='confirm_ticket'),
    path('espace/comptes/', staff_user_list, name='staff_user_list'),
    path('espace/comptes/nouveau/', staff_user_create, name='staff_user_create'),
    path('espace/comptes/<int:pk>/modifier/', staff_user_edit, name='staff_user_edit'),
]
