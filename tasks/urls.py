from django.urls import path

from . import views

app_name = 'tasks'

urlpatterns = [
    # Публичная главная страница.
    path('', views.home, name='home'),

    # Список задач текущего пользователя.
    path('tasks/', views.task_list, name='list'),

    # Создание новой задачи.
    path('tasks/new/', views.task_create, name='create'),

    # Редактирование задачи владельцем.
    path('tasks/<int:task_id>/edit/', views.task_edit, name='edit'),

    # Подтверждение и удаление задачи владельцем.
    path('tasks/<int:task_id>/delete/', views.task_delete, name='delete'),

    # Переключение состояния выполнения (только POST).
    path('tasks/<int:task_id>/toggle/', views.task_toggle, name='toggle'),
]
