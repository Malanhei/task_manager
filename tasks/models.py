from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Task(models.Model):
    """Задача, принадлежащая одному пользователю."""

    PRIORITY_LOW = 'low'
    PRIORITY_NORMAL = 'normal'
    PRIORITY_HIGH = 'high'

    PRIORITY_CHOICES = [
        (PRIORITY_LOW, 'Низкий'),
        (PRIORITY_NORMAL, 'Обычный'),
        (PRIORITY_HIGH, 'Высокий'),
    ]

    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='tasks',
        verbose_name='Владелец',
    )
    title = models.CharField(max_length=200, verbose_name='Название')
    description = models.TextField(blank=True, verbose_name='Описание')
    date_added = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    due_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Срок выполнения',
    )
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default=PRIORITY_NORMAL,
        verbose_name='Приоритет',
    )
    completed = models.BooleanField(default=False, verbose_name='Выполнена')

    class Meta:
        verbose_name = 'Задача'
        verbose_name_plural = 'Задачи'
        ordering = ['completed', 'due_date', 'date_added', 'id']

    def __str__(self):
        """Возвращает понятное название задачи."""
        return self.title

    @property
    def is_overdue(self):
        """Просрочена ли активная задача."""
        return (
            not self.completed
            and self.due_date is not None
            and self.due_date < timezone.now()
        )
