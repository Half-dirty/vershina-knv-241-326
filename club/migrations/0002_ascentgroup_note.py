import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('club', '0001_initial')]
    operations = [
        migrations.AddField(
            model_name='ascentgroup',
            name='note',
            field=models.TextField(
                blank=True, null=True, validators=[django.core.validators.MaxLengthValidator(1000)],
                verbose_name='Примечание',
            ),
        ),
    ]
