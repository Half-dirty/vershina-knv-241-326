import pytest
from django.urls import reverse
from django.utils import timezone

from club.models import AscentGroup, Climber, Mountain

pytestmark = pytest.mark.django_db


@pytest.fixture
def employee_client(client, django_user_model):
    client.force_login(django_user_model.objects.create_user(username='lr8'))
    return client


@pytest.fixture
def closed_group():
    mountain = Mountain.objects.create(name='Белуха', height=4506, country='Россия', region='Алтай')
    start = timezone.now()
    return AscentGroup.objects.create(
        name='Учебная группа', mountain=mountain, started_at=start, ended_at=start,
    )


def test_note_can_be_changed_after_ascent(employee_client, closed_group):
    url = reverse('group', args=[closed_group.pk])
    response = employee_client.post(url, {'action': 'note', 'note': 'Маршрут пройден'})
    assert response.status_code == 302
    closed_group.refresh_from_db()
    assert closed_group.note == 'Маршрут пройден'
    assert closed_group.ended_at is not None
    assert closed_group.members.count() == 0


def test_note_above_limit_is_rejected(employee_client, closed_group):
    response = employee_client.post(
        reverse('group', args=[closed_group.pk]), {'action': 'note', 'note': 'а' * 1001},
    )
    assert response.status_code == 200 and 'note' in response.context['note_form'].errors
    closed_group.refresh_from_db()
    assert closed_group.note is None


@pytest.mark.parametrize('phone,expected', [('', None), ('+7 (900) 000-00-00', '+7 (900) 000-00-00')])
def test_phone_is_optional_and_saved(employee_client, phone, expected):
    response = employee_client.post(
        reverse('climber_new'), {'full_name': 'Учебный участник', 'address': 'Учебный адрес', 'phone': phone},
    )
    assert response.status_code == 302
    assert Climber.objects.get(full_name='Учебный участник').phone == expected


def test_invalid_phone_is_rejected(employee_client):
    response = employee_client.post(
        reverse('climber_new'), {'full_name': 'Учебный участник', 'address': 'Учебный адрес', 'phone': 'abc'},
    )
    assert 'phone' in response.context['form'].errors
    assert not Climber.objects.exists()
