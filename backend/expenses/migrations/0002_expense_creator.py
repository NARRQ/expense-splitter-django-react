from django.conf import settings
from django.db import migrations, models


def backfill_creator(apps, schema_editor):
    expenses = apps.get_model('expenses', 'Expense').objects.using(schema_editor.connection.alias)
    expenses.filter(creator_id__isnull=True).update(creator_id=models.F('payer_id'))


class Migration(migrations.Migration):
    dependencies = [('expenses', '0001_initial')]
    operations = [
        migrations.AddField('expense', 'creator', models.ForeignKey(
            settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_expenses', null=True)),
        migrations.RunPython(backfill_creator, migrations.RunPython.noop),
        migrations.AlterField('expense', 'creator', models.ForeignKey(
            settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_expenses')),
    ]
