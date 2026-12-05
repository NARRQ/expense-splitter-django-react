from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .balance_api import group_balances
from .expense_api import ExpenseDetailView, ExpenseListCreateView
from .views import AddMemberView, GroupListCreateView, RegisterView

urlpatterns = [
    path('auth/register/', RegisterView.as_view(), name='register'),
    path('auth/login/', TokenObtainPairView.as_view(), name='login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='refresh'),
    path('groups/', GroupListCreateView.as_view(), name='groups'),
    path('groups/<int:group_pk>/members/', AddMemberView.as_view(), name='group-members'),
    path('groups/<int:group_pk>/expenses/', ExpenseListCreateView.as_view(), name='expenses'),
    path('groups/<int:group_pk>/expenses/<int:pk>/', ExpenseDetailView.as_view(), name='expense-detail'),
    path('groups/<int:group_id>/balances/', group_balances, name='balances'),
]
