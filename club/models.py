from django.conf import settings
from django.core.validators import MaxLengthValidator, MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models


class Mountain(models.Model):
    name = models.CharField('Название', max_length=120)
    height = models.IntegerField('Высота, м', validators=[MinValueValidator(1), MaxValueValidator(10000)])
    country = models.CharField('Страна', max_length=100)
    region = models.CharField('Район', max_length=160)

    class Meta:
        ordering = ['name', 'pk']
        constraints = [models.CheckConstraint(condition=models.Q(height__range=(1, 10000)), name='mountain_height_range')]

    def __str__(self):
        return f'{self.name} · {self.country}, {self.region}'


class Climber(models.Model):
    full_name = models.CharField('ФИО', max_length=180)
    address = models.CharField('Адрес', max_length=250)
    phone = models.CharField(
        'Телефон', max_length=30, blank=True, null=True,
        validators=[RegexValidator(r'\A\+?[0-9][0-9 ()-]*[0-9]\Z', 'Некорректный номер телефона.')],
    )

    class Meta:
        ordering = ['full_name', 'pk']

    def __str__(self):
        return f'{self.full_name} (№ {self.pk})'


class AscentGroup(models.Model):
    name = models.CharField('Название группы', max_length=140)
    mountain = models.ForeignKey(Mountain, on_delete=models.PROTECT, related_name='ascents', verbose_name='Вершина')
    started_at = models.DateTimeField('Начало восхождения')
    ended_at = models.DateTimeField('Завершение', null=True, blank=True)
    note = models.TextField('Примечание', blank=True, null=True, validators=[MaxLengthValidator(1000)])
    members = models.ManyToManyField(Climber, through='Membership', related_name='ascents')

    class Meta:
        ordering = ['started_at', 'pk']
        constraints = [models.CheckConstraint(condition=models.Q(ended_at__isnull=True) | models.Q(ended_at__gte=models.F('started_at')), name='ascent_chronology')]

    def __str__(self):
        return self.name


class Membership(models.Model):
    group = models.ForeignKey(AscentGroup, on_delete=models.PROTECT, related_name='memberships')
    climber = models.ForeignKey(Climber, on_delete=models.PROTECT, related_name='memberships')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['group', 'climber'], name='unique_group_climber')]


class Event(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    code = models.CharField(max_length=60)
    object_ref = models.CharField(max_length=100, blank=True)
    message = models.CharField(max_length=300)

    class Meta:
        ordering = ['-created_at', '-pk']
