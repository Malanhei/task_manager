from django import forms

from .models import Task


class TaskForm(forms.ModelForm):
    """Форма создания и редактирования задачи.

    Поля owner и date_added намеренно отсутствуют: владелец назначается
    в представлении из request.user, а дата создания заполняется автоматически.
    """

    due_date = forms.DateTimeField(
        label='Срок выполнения',
        required=False,
        input_formats=[
            '%Y-%m-%dT%H:%M',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%d %H:%M',
            '%d.%m.%Y %H:%M',
        ],
        widget=forms.DateTimeInput(
            format='%Y-%m-%dT%H:%M',
            attrs={'type': 'datetime-local'},
        ),
        error_messages={
            'invalid': 'Введите корректные дату и время, например 31.12.2026 18:00.',
        },
    )

    class Meta:
        model = Task
        fields = ['title', 'description', 'due_date', 'priority', 'completed']
        labels = {
            'title': 'Название',
            'description': 'Описание',
            'priority': 'Приоритет',
            'completed': 'Задача выполнена',
        }
        widgets = {
            'title': forms.TextInput(
                attrs={'placeholder': 'Например, подготовить отчёт'},
            ),
            'description': forms.Textarea(
                attrs={
                    'rows': 4,
                    'placeholder': 'Подробности задачи (необязательно)',
                },
            ),
            'priority': forms.Select(),
            'completed': forms.CheckboxInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_fields(
            ['title', 'description', 'due_date', 'priority', 'completed'],
        )
