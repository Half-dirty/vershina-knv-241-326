from datetime import date, datetime, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from club import queries, services
from club.models import AscentGroup, Climber, Membership, Mountain

pytestmark = pytest.mark.django_db


@pytest.fixture
def employee(django_user_model):
    return django_user_model.objects.create_user(username="lr7-employee")


@pytest.fixture
def employee_client(client, employee):
    client.force_login(employee)
    return client


@pytest.fixture
def mountain_data():
    return {
        "name": "Учебная вершина",
        "height": 1500,
        "country": "Россия",
        "region": "Учебный район",
    }


@pytest.fixture
def mountain(mountain_data):
    return Mountain.objects.create(**mountain_data)


@pytest.fixture
def other_mountain(mountain_data):
    return Mountain.objects.create(
        name="Вторая вершина",
        height=mountain_data["height"],
        country=mountain_data["country"],
        region=mountain_data["region"],
    )


@pytest.fixture
def climber():
    return Climber.objects.create(
        full_name="Учебный участник",
        address="Учебный адрес",
    )


@pytest.fixture
def ascent_start():
    return timezone.make_aware(datetime(2026, 6, 10, 9))


@pytest.fixture
def create_ascent(mountain, ascent_start):
    def create(name, *, peak=mountain, started_at=ascent_start, ended_at=None):
        return AscentGroup.objects.create(
            name=name,
            mountain=peak,
            started_at=started_at,
            ended_at=ended_at,
        )

    return create


def test_t03_mountain_history_is_filtered_and_chronological(
    employee_client, mountain, other_mountain, ascent_start, create_ascent
):
    late = create_ascent("Поздняя группа", started_at=ascent_start + timedelta(days=1))
    early = create_ascent("Ранняя группа")
    create_ascent("Группа другой вершины", peak=other_mountain)

    response = employee_client.get(reverse("groups"), {"mountain": mountain.pk})

    assert response.status_code == 200
    assert list(response.context["page"].object_list) == [early, late]


def test_t04_new_mountain_is_saved(employee, mountain_data):
    new_mountain = services.save_mountain(mountain_data, user=employee)

    assert Mountain.objects.count() == 1
    assert Mountain.objects.values(*mountain_data).get(pk=new_mountain.pk) == mountain_data


def test_t05_zero_height_is_rejected(employee_client, mountain_data):
    response = employee_client.post(
        reverse("mountain_new"),
        {**mountain_data, "height": 0},
    )

    assert response.status_code == 200
    assert response.context["form"].has_error("height", "min_value")
    assert not Mountain.objects.exists()


def test_t06_mountain_without_ascents_can_be_edited(
    employee, mountain, mountain_data
):
    new_name = "Уточнённое название"
    services.save_mountain(
        {**mountain_data, "name": new_name}, mountain.pk, user=employee
    )

    mountain.refresh_from_db()
    assert mountain.name == new_name


def test_t07_mountain_with_ascent_cannot_be_edited(
    employee, mountain, mountain_data, create_ascent
):
    create_ascent("Зарегистрированная группа")

    with pytest.raises(services.Rejection) as rejection:
        services.save_mountain(
            {**mountain_data, "name": "Другое название"}, mountain.pk, user=employee
        )

    assert rejection.value.code == "MOUNTAIN_IN_USE"
    mountain.refresh_from_db()
    assert mountain.name == mountain_data["name"]


def test_t08_period_returns_unique_climbers(climber, ascent_start, create_ascent):
    boundary = timezone.make_aware(datetime(2026, 6, 10))
    overlapping = create_ascent(
        "Группа на границе",
        started_at=boundary - timedelta(hours=4),
        ended_at=boundary,
    )
    open_ascent = create_ascent("Открытая группа")
    outside = create_ascent(
        "Группа следующего дня",
        started_at=ascent_start + timedelta(days=1),
    )
    other_climber = Climber.objects.create(
        full_name="Участник другого периода", address="Учебный адрес"
    )
    Membership.objects.create(group=overlapping, climber=climber)
    Membership.objects.create(group=open_ascent, climber=climber)
    Membership.objects.create(group=outside, climber=other_climber)

    day = date(2026, 6, 10)
    assert list(queries.climbers_in_period(day, day)) == [climber]


def test_t09_member_can_join_an_open_group(employee, climber, create_ascent):
    group = create_ascent("Открытая группа")

    membership = services.add_member(group.pk, climber=climber, user=employee)

    assert membership.group_id == group.pk
    assert list(group.members.all()) == [climber]


def test_t10_member_cannot_join_twice(employee, climber, create_ascent):
    group = create_ascent("Открытая группа")
    Membership.objects.create(group=group, climber=climber)

    with pytest.raises(services.Rejection) as rejection:
        services.add_member(group.pk, climber=climber, user=employee)

    assert rejection.value.code == "DUPLICATE_MEMBER"
    assert list(group.members.all()) == [climber]


def test_t11_pair_counts_only_completed_ascents(
    mountain, climber, ascent_start, create_ascent
):
    complete = create_ascent(
        "Завершённое восхождение", ended_at=ascent_start + timedelta(hours=3)
    )
    open_ascent = create_ascent(
        "Открытое восхождение", started_at=ascent_start + timedelta(days=1)
    )
    Membership.objects.create(group=complete, climber=climber)
    Membership.objects.create(group=open_ascent, climber=climber)

    page = queries.pair_rows(
        Climber.objects.filter(pk=climber.pk),
        Mountain.objects.filter(pk=mountain.pk),
        page_number=1,
    )

    assert len(page.object_list) == 1
    person, peak, count = page.object_list[0]
    assert (person[0], peak[0]) == (climber.pk, mountain.pk)
    assert count == 1


def test_t12_pair_without_ascents_has_zero_count(mountain, climber):
    page = queries.pair_rows(
        Climber.objects.filter(pk=climber.pk),
        Mountain.objects.filter(pk=mountain.pk),
        page_number=1,
    )

    assert len(page.object_list) == 1
    person, peak, count = page.object_list[0]
    assert (person[0], peak[0]) == (climber.pk, mountain.pk)
    assert count == 0


def test_t13_new_ascent_is_open(employee_client, mountain, ascent_start):
    response = employee_client.post(
        reverse("group_new"),
        {
            "name": "Новая учебная группа",
            "mountain": mountain.pk,
            "started_at": ascent_start.strftime("%Y-%m-%dT%H:%M"),
        },
    )

    assert response.status_code == 302
    group = AscentGroup.objects.get(name="Новая учебная группа")
    assert response.url == reverse("group", kwargs={"pk": group.pk})
    assert group.mountain_id == mountain.pk
    assert group.started_at == ascent_start
    assert group.ended_at is None


def test_t14_mountain_counts_unique_visitors(
    mountain, other_mountain, climber, ascent_start, create_ascent
):
    first = create_ascent(
        "Первый выход", ended_at=ascent_start + timedelta(hours=2)
    )
    second = create_ascent(
        "Повторный выход",
        started_at=ascent_start + timedelta(days=1),
        ended_at=ascent_start + timedelta(days=1, hours=2),
    )
    Membership.objects.create(group=first, climber=climber)
    Membership.objects.create(group=second, climber=climber)

    visitors = {result.pk: result.people for result in queries.mountain_totals()}

    assert visitors[mountain.pk] == 1
    assert visitors[other_mountain.pk] == 0
