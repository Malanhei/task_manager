from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = 'users'

urlpatterns = [
    # Вход по логину и паролю.
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='users/login.html',
            redirect_authenticated_user=True,
        ),
        name='login',
    ),

    # Регистрация нового пользователя.
    path('register/', views.register, name='register'),

    # Выход только методом POST.
    path('logout/', views.logout_view, name='logout'),
]
