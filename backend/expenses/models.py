from typing import TYPE_CHECKING

from django.conf import settings
from django.db import models


class Group(models.Model):
    name = models.CharField(max_length=150)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='expense_groups')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Expense(models.Model):
    if TYPE_CHECKING:
        payer_id: int
        splits: models.Manager["Split"]

    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_expenses')
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='expenses')
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='paid_expenses')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=255)
    date = models.DateField()

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name='expense_amount_positive')]

    def __str__(self):
        return self.description


class Split(models.Model):
    if TYPE_CHECKING:
        user_id: int

    expense = models.ForeignKey(Expense, on_delete=models.CASCADE, related_name='splits')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='expense_splits')
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['expense', 'user'], name='one_split_per_user'),
            models.CheckConstraint(condition=models.Q(amount__gte=0), name='split_amount_nonnegative'),
        ]

    def __str__(self):
        return f'{self.user}: {self.amount}'
