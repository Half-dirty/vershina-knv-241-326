from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import DatabaseError, connection
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from . import forms, queries, services
from .hooks import rejected
from .models import AscentGroup, Climber, Event, Mountain


def not_found(request, exception):
    return render(request, 'error.html', {'title': 'Страница не найдена', 'description': 'Запрошенная запись или раздел отсутствует.'}, status=404)


def unavailable(request):
    return render(request, 'error.html', {'title': 'Сервис временно недоступен', 'description': 'Операцию не удалось завершить. Перед повтором необходимо проверить состояние записи.'}, status=500)


def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except DatabaseError:
        return JsonResponse({'status': 'unavailable'}, status=503)
    return JsonResponse({'status': 'ok', 'environment': settings.APP_ENV, 'version': settings.APP_VERSION})


def paginated(request, items, key='page'):
    return Paginator(items, 30).get_page(request.GET.get(key))


def query_params(request, page_key='page'):
    params = request.GET.copy()
    params.pop(page_key, None)
    return params.urlencode()


def reject_form(request, form, ref=''):
    if form.errors:
        rejected.send(sender=type(form), user=request.user, code='INVALID_INPUT', message='Некорректные значения полей формы.', object_ref=ref)


def apply(request, form, operation, success, ref=''):
    if not form.is_valid():
        reject_form(request, form, ref)
        return None
    try:
        result = operation()
    except services.Rejection as error:
        form.add_error(None, error.message)
        return None
    messages.success(request, success)
    return result if result is not None else True


@login_required
def home(request):
    return render(request, 'home.html', {'mountains': Mountain.objects.count(), 'climbers': Climber.objects.count(),
                                        'groups': AscentGroup.objects.count(), 'active': AscentGroup.objects.filter(ended_at__isnull=True).count()})


@login_required
def mountains(request):
    search = request.GET.get('q', '').strip()[:120]
    sort = request.GET.get('sort', 'name')
    orders = {
        'name': ('name', 'pk'),
        'height_asc': ('height', 'name', 'pk'),
        'height_desc': ('-height', 'name', 'pk'),
    }
    if sort not in orders:
        sort = 'name'
    items = queries.mountain_totals()
    if search:
        items = items.filter(
            Q(name__icontains=search)
            | Q(country__icontains=search)
            | Q(region__icontains=search)
        )
    items = items.order_by(*orders[sort])
    return render(request, 'mountains.html', {
        'page': paginated(request, items),
        'q': search,
        'sort': sort,
        'params': query_params(request),
    })

@login_required
def edit_mountain(request, pk=None):
    instance = get_object_or_404(Mountain, pk=pk) if pk else None
    form = forms.MountainForm(request.POST if request.method == 'POST' else None, instance=instance)
    if request.method == 'POST' and apply(request, form, lambda: services.save_mountain(form.cleaned_data, pk, user=request.user), 'Вершина сохранена.', f'mountain:{pk}' if pk else ''):
        return redirect('mountains')
    return render(request, 'form.html', {'form': form, 'title': 'Изменение вершины' if pk else 'Новая вершина', 'back': 'mountains'})


@login_required
def climbers(request):
    search = request.GET.get('q', '').strip()[:180]
    items = Climber.objects.all()
    if search:
        items = items.filter(full_name__icontains=search)
    return render(request, 'climbers.html', {'page': paginated(request, items), 'q': search, 'params': query_params(request)})


@login_required
def edit_climber(request, pk=None):
    instance = get_object_or_404(Climber, pk=pk) if pk else None
    form = forms.ClimberForm(request.POST if request.method == 'POST' else None, instance=instance)
    if request.method == 'POST' and apply(request, form, lambda: services.save_climber(form.cleaned_data, pk, user=request.user), 'Карточка сохранена.', f'climber:{pk}' if pk else ''):
        return redirect('climbers')
    return render(request, 'form.html', {'form': form, 'title': 'Изменение карточки' if pk else 'Новый альпинист', 'back': 'climbers'})


@login_required
def groups(request):
    items = AscentGroup.objects.all()
    has_period = bool(request.GET.get('first') or request.GET.get('last'))
    period_form = forms.PeriodForm(request.GET if has_period else None)
    if period_form.is_bound:
        if period_form.is_valid():
            items = queries.overlapping_groups(
                period_form.cleaned_data['first'], period_form.cleaned_data['last']
            )
        else:
            reject_form(request, period_form)
            items = items.none()

    filter_form = forms.MountainFilter(request.GET)
    if filter_form.is_valid():
        if filter_form.cleaned_data['mountain']:
            items = items.filter(mountain=filter_form.cleaned_data['mountain'])
    else:
        reject_form(request, filter_form)
        items = items.none()

    items = items.select_related('mountain').prefetch_related('members')
    return render(request, 'groups.html', {
        'page': paginated(request, items),
        'filter_form': filter_form,
        'period_form': period_form,
        'params': query_params(request),
    })


@login_required
def new_group(request):
    form = forms.GroupForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST':
        group = apply(request, form, lambda: services.create_group(form.cleaned_data, user=request.user), 'Группа создана.')
        if group:
            return redirect('group', pk=group.pk)
    return render(request, 'form.html', {'form': form, 'title': 'Новое восхождение', 'back': 'groups'})


@login_required
def group_detail(request, pk):
    group = get_object_or_404(AscentGroup.objects.select_related('mountain'), pk=pk)
    member_form, new_form, finish_form = forms.MemberForm(), forms.ClimberForm(), forms.FinishForm()
    note_form = forms.GroupNoteForm(instance=group)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'member':
            member_form = forms.MemberForm(request.POST)
            result = apply(request, member_form, lambda: services.add_member(pk, climber=member_form.cleaned_data['climber'], user=request.user), 'Участник добавлен.', f'group:{pk}')
        elif action == 'new_member':
            new_form = forms.ClimberForm(request.POST)
            result = apply(request, new_form, lambda: services.add_member(pk, data=new_form.cleaned_data, user=request.user), 'Участник добавлен.', f'group:{pk}')
        elif action == 'finish':
            finish_form = forms.FinishForm(request.POST)
            result = apply(request, finish_form, lambda: services.finish_group(pk, finish_form.cleaned_data['ended_at'], user=request.user), 'Восхождение завершено.', f'group:{pk}')
        elif action == 'note':
            note_form = forms.GroupNoteForm(request.POST, instance=group)
            result = apply(request, note_form, lambda: services.save_group_note(pk, note_form.cleaned_data['note'], user=request.user), 'Примечание сохранено.', f'group:{pk}')
        else:
            rejected.send(sender=group_detail, user=request.user, code='INVALID_ACTION', message='Неизвестная операция.', object_ref=f'group:{pk}')
            result = None
        if result:
            return redirect('group', pk=pk)
        if group.ended_at is not None and action in ('member', 'new_member', 'finish'):
            messages.error(request, 'Состав завершённой группы не изменяется.')
    return render(request, 'group.html', {'group': group, 'member_form': member_form, 'new_form': new_form, 'finish_form': finish_form, 'note_form': note_form})


@login_required
def reports(request):
    tab = request.GET.get('tab', 'period')
    context = {'tab': tab, 'params': query_params(request)}
    if tab == 'counts':
        form = forms.ReportFilter(request.GET)
        people, peaks = Climber.objects.all(), Mountain.objects.all()
        if form.is_valid():
            if form.cleaned_data['climber']:
                people = people.filter(pk=form.cleaned_data['climber'].pk)
            if form.cleaned_data['mountain']:
                peaks = peaks.filter(pk=form.cleaned_data['mountain'].pk)
        else:
            reject_form(request, form)
            people = people.none()
        context.update(form=form, page=queries.pair_rows(people, peaks, request.GET.get('page')))
    elif tab == 'visitors':
        context['page'] = paginated(request, queries.mountain_totals())
    else:
        context['tab'] = 'period'
        bound = 'first' in request.GET or 'last' in request.GET
        form = forms.PeriodForm(request.GET if bound else None)
        context['form'] = form
        if bound:
            if form.is_valid():
                context['page'] = paginated(request, queries.climbers_in_period(form.cleaned_data['first'], form.cleaned_data['last']))
            else:
                reject_form(request, form)
    return render(request, 'reports.html', context)


@login_required
def journal(request):
    return render(request, 'journal.html', {'page': paginated(request, Event.objects.select_related('user')), 'params': ''})
