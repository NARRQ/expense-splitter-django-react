from django.contrib import admin

from .models import Expense, Group, Split

admin.site.register([Group, Expense, Split])
