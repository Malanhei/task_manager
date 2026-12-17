"""Корневые URL-маршруты проекта task_manager."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('users/', include('users.urls')),
    path('', include('tasks.urls')),
]
