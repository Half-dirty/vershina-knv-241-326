from functools import wraps
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from .hooks import rejected
from .models import AscentGroup, Climber, Membership, Mountain


class Rejection(Exception):
    def __init__(self, code, message, ref=''):
        self.code, self.message, self.ref = code, message, ref
        super().__init__(message)


def checked(operation):
    @wraps(operation)
    def run(*args, user, **kwargs):
        try:
            with transaction.atomic():
                return operation(*args, **kwargs)
        except (Rejection, IntegrityError, ValidationError) as error:
            if isinstance(error, Rejection):
                refusal = error
            else:
                refusal = Rejection('INVALID_DATA', 'Не удалось сохранить данные. Проверьте значения и повторите операцию.')
            rejected.send(sender=operation, user=user, code=refusal.code, message=refusal.message, object_ref=refusal.ref)
            raise refusal from error
    return run


@checked
def save_mountain(data, pk=None):
    mountain = Mountain.objects.select_for_update().get(pk=pk) if pk else Mountain()
    if pk and mountain.ascents.exists():
        raise Rejection('MOUNTAIN_IN_USE', 'Вершину нельзя изменять: есть восхождения.', f'mountain:{pk}')
    for field in ('name', 'height', 'country', 'region'):
        setattr(mountain, field, data[field])
    mountain.full_clean()
    mountain.save()
    return mountain


@checked
def save_climber(data, pk=None):
    climber = Climber.objects.select_for_update().get(pk=pk) if pk else Climber()
    for field, value in data.items():
        setattr(climber, field, value)
    climber.full_clean()
    climber.save()
    return climber


@checked
def create_group(data):
    mountain = Mountain.objects.select_for_update().get(pk=data['mountain'].pk)
    group = AscentGroup(name=data['name'], mountain=mountain, started_at=data['started_at'])
    group.full_clean()
    group.save()
    return group


def open_group(pk):
    group = AscentGroup.objects.select_for_update().get(pk=pk)
    if group.ended_at is not None:
        raise Rejection('GROUP_CLOSED', 'Состав завершённой группы не изменяется.', f'group:{pk}')
    return group


@checked
def save_group_note(pk, note):
    group = AscentGroup.objects.select_for_update().get(pk=pk)
    group.note = note or None
    group.full_clean()
    group.save(update_fields=['note'])
    return group


@checked
def add_member(pk, climber=None, data=None):
    group = open_group(pk)
    if data is not None:
        climber = Climber(**data)
        climber.full_clean()
        climber.save()
    if group.memberships.filter(climber=climber).exists():
        raise Rejection('DUPLICATE_MEMBER', 'Альпинист уже включён в группу.', f'group:{pk}')
    return Membership.objects.create(group=group, climber=climber)


@checked
def finish_group(pk, ended_at):
    group = open_group(pk)
    if ended_at < group.started_at:
        raise Rejection('INVALID_DATES', 'Проверьте время окончания.', f'group:{pk}')
    if not group.memberships.exists():
        raise Rejection('EMPTY_GROUP', 'Добавьте участников.', f'group:{pk}')
    group.ended_at = ended_at
    group.save(update_fields=['ended_at'])
