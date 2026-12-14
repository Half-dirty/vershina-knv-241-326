import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='Mountain', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('name', models.CharField(max_length=120, verbose_name='Название')),
            ('height', models.IntegerField(validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(10000)], verbose_name='Высота, м')),
            ('country', models.CharField(max_length=100, verbose_name='Страна')),
            ('region', models.CharField(max_length=160, verbose_name='Район')),
        ], options={'ordering': ['name', 'pk'], 'constraints': [models.CheckConstraint(condition=models.Q(height__range=(1, 10000)), name='mountain_height_range')]}),
        migrations.CreateModel(name='Climber', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('full_name', models.CharField(max_length=180, verbose_name='ФИО')),
            ('address', models.CharField(max_length=250, verbose_name='Адрес')),
        ], options={'ordering': ['full_name', 'pk']}),
        migrations.CreateModel(name='AscentGroup', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('name', models.CharField(max_length=140, verbose_name='Название группы')),
            ('started_at', models.DateTimeField(verbose_name='Начало восхождения')),
            ('ended_at', models.DateTimeField(blank=True, null=True, verbose_name='Завершение')),
            ('mountain', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='ascents', to='club.mountain', verbose_name='Вершина')),
        ], options={'ordering': ['started_at', 'pk'], 'constraints': [models.CheckConstraint(condition=models.Q(ended_at__isnull=True) | models.Q(ended_at__gte=models.F('started_at')), name='ascent_chronology')]}),
        migrations.CreateModel(name='Membership', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('group', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='memberships', to='club.ascentgroup')),
            ('climber', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='memberships', to='club.climber')),
        ], options={'constraints': [models.UniqueConstraint(fields=('group', 'climber'), name='unique_group_climber')]}),
        migrations.AddField(model_name='ascentgroup', name='members', field=models.ManyToManyField(related_name='ascents', through='club.Membership', to='club.climber')),
        migrations.CreateModel(name='Event', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('user', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ('code', models.CharField(max_length=60)),
            ('object_ref', models.CharField(blank=True, max_length=100)),
            ('message', models.CharField(max_length=300)),
        ], options={'ordering': ['-created_at', '-pk']}),
    ]
