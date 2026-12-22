import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('club', '0002_ascentgroup_note')]
    operations = [
        migrations.AddField(
            model_name='climber',
            name='phone',
            field=models.CharField(
                blank=True, null=True, max_length=30,
                validators=[django.core.validators.RegexValidator(
                    r'\A\+?[0-9][0-9 ()-]*[0-9]\Z', 'Некорректный номер телефона.',
                )],
                verbose_name='Телефон',
            ),
        ),
    ]
