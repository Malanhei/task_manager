from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Case, IntegerField, Value, When
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import TaskForm
from .models import Task


def _ordered_tasks(user):
    """Задачи пользователя в рекомендуемом порядке.

    Сначала активные, затем выполненные; внутри группы — высокий приоритет
    раньше обычного и низкого; ближайший срок раньше, задачи без срока — в конце.
    Дополнительные ключи делают порядок стабильным между перезагрузками.
    """
    priority_order = Case(
        When(priority=Task.PRIORITY_HIGH, then=Value(0)),
        When(priority=Task.PRIORITY_NORMAL, then=Value(1)),
        default=Value(2),
        output_field=IntegerField(),
    )
    no_due_date = Case(
        When(due_date__isnull=True, then=Value(1)),
        default=Value(0),
        output_field=IntegerField(),
    )
    return (
        Task.objects.filter(owner=user)
        .annotate(priority_order=priority_order, no_due_date=no_due_date)
        .order_by(
            'completed',
            'priority_order',
            'no_due_date',
            'due_date',
            'date_added',
            'id',
        )
    )


def home(request):
    """Публичная домашняя страница."""
    return render(request, 'tasks/home.html')


@login_required
def task_list(request):
    """Список только задач текущего пользователя."""
    tasks = list(_ordered_tasks(request.user))
    context = {
        'tasks': tasks,
        'total_count': len(tasks),
        'active_count': sum(not task.completed for task in tasks),
        'completed_count': sum(task.completed for task in tasks),
    }
    return render(request, 'tasks/task_list.html', context)


@login_required
def task_create(request):
    """Создаёт задачу и всегда назначает её владельцем текущего пользователя."""
    if request.method == 'POST':
        form = TaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            task.owner = request.user
            task.save()
            messages.success(request, f'Задача «{task.title}» создана.')
            return redirect('tasks:list')
    else:
        form = TaskForm()

    context = {
        'form': form,
        'page_title': 'Новая задача',
        'submit_label': 'Создать задачу',
    }
    return render(request, 'tasks/task_form.html', context)


@login_required
def task_edit(request, task_id):
    """Редактирует только задачу текущего пользователя."""
    task = get_object_or_404(Task, id=task_id, owner=request.user)

    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task)
        if form.is_valid():
            task = form.save()
            messages.success(request, f'Задача «{task.title}» обновлена.')
            return redirect('tasks:list')
    else:
        form = TaskForm(instance=task)

    context = {
        'form': form,
        'task': task,
        'page_title': 'Редактирование задачи',
        'submit_label': 'Сохранить изменения',
    }
    return render(request, 'tasks/task_form.html', context)


@login_required
@require_http_methods(['GET', 'POST'])
def task_delete(request, task_id):
    """Показывает подтверждение (GET) и удаляет задачу только по POST."""
    task = get_object_or_404(Task, id=task_id, owner=request.user)

    if request.method == 'POST':
        title = task.title
        task.delete()
        messages.success(request, f'Задача «{title}» удалена.')
        return redirect('tasks:list')

    return render(request, 'tasks/task_confirm_delete.html', {'task': task})


@login_required
def task_toggle(request, task_id):
    """Переключает состояние выполнения только по POST и только у владельца."""
    # Сначала проверяем владельца: чужой или несуществующий ID всегда даёт 404.
    task = get_object_or_404(Task, id=task_id, owner=request.user)
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    task.completed = not task.completed
    task.save(update_fields=['completed'])

    if task.completed:
        messages.success(request, f'Задача «{task.title}» отмечена выполненной.')
    else:
        messages.info(request, f'Задача «{task.title}» возвращена в работу.')
    return redirect('tasks:list')
