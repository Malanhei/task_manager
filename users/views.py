from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST


def register(request):
    """Регистрирует нового пользователя и сразу выполняет вход."""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('tasks:list')
    else:
        form = UserCreationForm()

    return render(request, 'users/register.html', {'form': form})


@require_POST
def logout_view(request):
    """Завершает сеанс только POST-запросом с CSRF-токеном."""
    logout(request)
    return redirect('tasks:home')
