from datetime import datetime, time, timedelta
from django.db.models import Count, Q
from django.utils import timezone
from .models import AscentGroup, Climber, Membership, Mountain


def date_bounds(first, last):
    if first > last:
        raise ValueError('Некорректный период.')
    return (timezone.make_aware(datetime.combine(first, time.min)),
            timezone.make_aware(datetime.combine(last + timedelta(days=1), time.min)))


def overlapping_groups(first, last):
    start, stop = date_bounds(first, last)
    return AscentGroup.objects.filter(started_at__lt=stop).filter(Q(ended_at__isnull=True) | Q(ended_at__gte=start))


def climbers_in_period(first, last):
    return Climber.objects.filter(ascents__in=overlapping_groups(first, last)).distinct()


def mountain_totals():
    return Mountain.objects.annotate(people=Count('ascents__members', filter=Q(ascents__ended_at__isnull=False), distinct=True), groups_count=Count('ascents', distinct=True))


def pair_rows(climbers, mountains, page_number, per_page=30):
    from django.core.paginator import Paginator
    people = list(climbers.values_list('pk', 'full_name'))
    peaks = list(mountains.values_list('pk', 'name'))
    total = len(people) * len(peaks)
    page = Paginator(range(total), per_page).get_page(page_number)
    pairs = [(people[i // len(peaks)], peaks[i % len(peaks)]) for i in page.object_list]
    person_ids = {person[0] for person, peak in pairs}
    mountain_ids = {peak[0] for person, peak in pairs}
    counts = {(r['climber_id'], r['group__mountain_id']): r['total'] for r in Membership.objects.filter(
        group__ended_at__isnull=False, climber_id__in=person_ids, group__mountain_id__in=mountain_ids
    ).values('climber_id', 'group__mountain_id').annotate(total=Count('pk'))}
    page.object_list = [(person, peak, counts.get((person[0], peak[0]), 0)) for person, peak in pairs]
    return page
