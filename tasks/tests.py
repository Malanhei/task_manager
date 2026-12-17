from datetime import datetime, timedelta

from django.contrib import admin
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .forms import TaskForm
from .models import Task


STRONG_PASSWORD = 'StrongPass!2026'
FAST_PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']


@override_settings(PASSWORD_HASHERS=FAST_PASSWORD_HASHERS)
class TaskModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='alice',
            password=STRONG_PASSWORD,
        )

    def test_str_returns_task_title(self):
        task = Task.objects.create(owner=self.user, title='Подготовить отчёт')
        self.assertEqual(str(task), 'Подготовить отчёт')

    def test_default_values(self):
        task = Task.objects.create(owner=self.user, title='Задача без настроек')
        self.assertEqual(task.priority, Task.PRIORITY_NORMAL)
        self.assertFalse(task.completed)
        self.assertIsNone(task.due_date)
        self.assertIsNotNone(task.date_added)

    def test_is_overdue_only_for_active_tasks_with_past_due_date(self):
        now = timezone.now()
        overdue = Task.objects.create(
            owner=self.user,
            title='Просроченная',
            due_date=now - timedelta(hours=1),
        )
        future = Task.objects.create(
            owner=self.user,
            title='Будущая',
            due_date=now + timedelta(hours=1),
        )
        completed_overdue = Task.objects.create(
            owner=self.user,
            title='Выполненная просроченная',
            due_date=now - timedelta(hours=1),
            completed=True,
        )
        without_due_date = Task.objects.create(
            owner=self.user,
            title='Без срока',
        )

        self.assertTrue(overdue.is_overdue)
        self.assertFalse(future.is_overdue)
        self.assertFalse(completed_overdue.is_overdue)
        self.assertFalse(without_due_date.is_overdue)

    def test_task_is_registered_in_admin(self):
        self.assertIn(Task, admin.site._registry)


@override_settings(PASSWORD_HASHERS=FAST_PASSWORD_HASHERS)
class TaskAccessTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username='alice',
            password=STRONG_PASSWORD,
        )
        self.bob = User.objects.create_user(
            username='bob',
            password=STRONG_PASSWORD,
        )
        self.alice_task = Task.objects.create(
            owner=self.alice,
            title='Задача Алисы',
            description='Описание задачи Алисы',
            due_date=timezone.now() + timedelta(days=1),
            priority=Task.PRIORITY_HIGH,
        )
        self.bob_task = Task.objects.create(
            owner=self.bob,
            title='Задача Боба',
            description='Описание задачи Боба',
            due_date=timezone.now() + timedelta(days=2),
            priority=Task.PRIORITY_NORMAL,
        )

    # --- Публичные страницы и авторизация ---

    def test_public_pages_are_available_without_login(self):
        for url_name in ('tasks:home', 'users:login', 'users:register'):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name))
                self.assertEqual(response.status_code, 200)

    def test_list_and_create_require_login(self):
        for url in (reverse('tasks:list'), reverse('tasks:create')):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(
                    response,
                    f'{reverse("users:login")}?next={url}',
                )

    def test_edit_delete_and_toggle_require_login(self):
        urls = [
            reverse('tasks:edit', args=[self.alice_task.id]),
            reverse('tasks:delete', args=[self.alice_task.id]),
            reverse('tasks:toggle', args=[self.alice_task.id]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertRedirects(
                    self.client.get(url),
                    f'{reverse("users:login")}?next={url}',
                )

    def test_anonymous_post_cannot_delete_or_toggle_task(self):
        delete_url = reverse('tasks:delete', args=[self.alice_task.id])
        toggle_url = reverse('tasks:toggle', args=[self.alice_task.id])

        response = self.client.post(delete_url)
        self.assertRedirects(
            response,
            f'{reverse("users:login")}?next={delete_url}',
        )
        self.assertTrue(Task.objects.filter(pk=self.alice_task.pk).exists())

        response = self.client.post(toggle_url)
        self.assertRedirects(
            response,
            f'{reverse("users:login")}?next={toggle_url}',
        )
        self.alice_task.refresh_from_db()
        self.assertFalse(self.alice_task.completed)

    # --- Список задач ---

    def test_list_shows_only_current_users_tasks(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse('tasks:list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Задача Алисы')
        self.assertNotContains(response, 'Задача Боба')
        self.assertEqual(
            list(response.context['tasks']),
            [self.alice_task],
        )

        self.client.force_login(self.bob)
        response = self.client.get(reverse('tasks:list'))
        self.assertContains(response, 'Задача Боба')
        self.assertNotContains(response, 'Задача Алисы')
        self.assertEqual(
            list(response.context['tasks']),
            [self.bob_task],
        )

    def test_list_is_ordered_by_priority_due_date_and_state(self):
        user = User.objects.create_user(
            username='order_user',
            password=STRONG_PASSWORD,
        )
        now = timezone.now()
        tasks = {
            'completed_high': Task.objects.create(
                owner=user,
                title='Выполненная высокий',
                priority=Task.PRIORITY_HIGH,
                due_date=now - timedelta(days=2),
                completed=True,
            ),
            'active_high_no_due': Task.objects.create(
                owner=user,
                title='Высокий без срока',
                priority=Task.PRIORITY_HIGH,
            ),
            'active_high_later': Task.objects.create(
                owner=user,
                title='Высокий через три дня',
                priority=Task.PRIORITY_HIGH,
                due_date=now + timedelta(days=3),
            ),
            'active_high_soon': Task.objects.create(
                owner=user,
                title='Высокий через день',
                priority=Task.PRIORITY_HIGH,
                due_date=now + timedelta(days=1),
            ),
            'active_high_overdue': Task.objects.create(
                owner=user,
                title='Высокий просроченный',
                priority=Task.PRIORITY_HIGH,
                due_date=now - timedelta(days=1),
            ),
            'active_normal': Task.objects.create(
                owner=user,
                title='Обычный через день',
                priority=Task.PRIORITY_NORMAL,
                due_date=now + timedelta(days=1),
            ),
            'active_low': Task.objects.create(
                owner=user,
                title='Низкий через день',
                priority=Task.PRIORITY_LOW,
                due_date=now + timedelta(days=1),
            ),
        }
        expected = [
            tasks['active_high_overdue'].title,
            tasks['active_high_soon'].title,
            tasks['active_high_later'].title,
            tasks['active_high_no_due'].title,
            tasks['active_normal'].title,
            tasks['active_low'].title,
            tasks['completed_high'].title,
        ]

        self.client.force_login(user)
        first_response = self.client.get(reverse('tasks:list'))
        second_response = self.client.get(reverse('tasks:list'))

        self.assertEqual(
            [task.title for task in first_response.context['tasks']],
            expected,
        )
        self.assertEqual(
            [task.title for task in second_response.context['tasks']],
            expected,
        )

    def test_list_marks_overdue_and_completed_with_text(self):
        overdue_task = Task.objects.create(
            owner=self.alice,
            title='Просроченная задача',
            due_date=timezone.now() - timedelta(hours=1),
            priority=Task.PRIORITY_HIGH,
        )
        completed_task = Task.objects.create(
            owner=self.alice,
            title='Выполненная задача',
            priority=Task.PRIORITY_LOW,
            completed=True,
        )
        normal_task = Task.objects.create(
            owner=self.alice,
            title='Обычная задача',
            priority=Task.PRIORITY_NORMAL,
        )

        self.client.force_login(self.alice)
        response = self.client.get(reverse('tasks:list'))

        self.assertContains(response, 'Просрочена')
        self.assertContains(response, 'Просрочено:')
        self.assertContains(response, 'В работе')
        self.assertContains(response, 'Выполнена')
        self.assertContains(response, 'Высокий приоритет')
        self.assertContains(response, 'Обычный приоритет')
        self.assertContains(response, 'Низкий приоритет')
        self.assertContains(response, 'task-card--overdue')
        self.assertContains(response, 'task-card--completed')
        self.assertEqual(
            {overdue_task.pk, completed_task.pk, normal_task.pk}.issubset(
                {task.pk for task in response.context['tasks']}
            ),
            True,
        )

    # --- Создание ---

    def test_create_task_assigns_current_user_and_ignores_injected_fields(self):
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse('tasks:create'),
            {
                'title': 'Новая задача',
                'description': 'Подробное описание',
                'due_date': '2027-01-15T10:30',
                'priority': Task.PRIORITY_HIGH,
                'owner': self.bob.pk,
                'date_added': '2000-01-01 00:00:00',
            },
        )

        self.assertRedirects(response, reverse('tasks:list'))
        task = Task.objects.get(title='Новая задача')
        self.assertEqual(task.owner, self.alice)
        self.assertEqual(task.description, 'Подробное описание')
        self.assertEqual(task.priority, Task.PRIORITY_HIGH)
        self.assertFalse(task.completed)
        self.assertIsNotNone(task.due_date)
        self.assertEqual(
            timezone.localtime(task.due_date).strftime('%Y-%m-%d %H:%M'),
            '2027-01-15 10:30',
        )
        self.assertNotEqual(task.date_added.year, 2000)

    def test_create_task_without_due_date(self):
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse('tasks:create'),
            {
                'title': 'Задача без срока',
                'description': '',
                'due_date': '',
                'priority': Task.PRIORITY_NORMAL,
            },
        )

        self.assertRedirects(response, reverse('tasks:list'))
        task = Task.objects.get(title='Задача без срока')
        self.assertIsNone(task.due_date)
        self.assertEqual(task.owner, self.alice)

    def test_create_form_excludes_owner_and_date_added(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse('tasks:create'))

        form = response.context['form']
        self.assertIsInstance(form, TaskForm)
        self.assertNotIn('owner', form.fields)
        self.assertNotIn('date_added', form.fields)
        self.assertIn('due_date', form.fields)
        self.assertEqual(form.fields['due_date'].widget.input_type, 'datetime-local')
        self.assertContains(response, 'type="datetime-local"')

    def test_create_with_invalid_due_date_shows_form_error(self):
        self.client.force_login(self.alice)
        initial_count = Task.objects.count()

        for invalid_due_date in ('not-a-date', '2027-13-45T99:99'):
            with self.subTest(due_date=invalid_due_date):
                response = self.client.post(
                    reverse('tasks:create'),
                    {
                        'title': 'Задача с ошибкой',
                        'description': '',
                        'due_date': invalid_due_date,
                        'priority': Task.PRIORITY_NORMAL,
                    },
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(Task.objects.count(), initial_count)
                self.assertIn('due_date', response.context['form'].errors)
                self.assertContains(
                    response,
                    'Введите корректные дату и время',
                )

    # --- Редактирование ---

    def test_edit_own_task_updates_fields(self):
        self.client.force_login(self.alice)
        edit_url = reverse('tasks:edit', args=[self.alice_task.id])

        self.assertEqual(self.client.get(edit_url).status_code, 200)

        response = self.client.post(
            edit_url,
            {
                'title': 'Обновлённая задача',
                'description': 'Новое описание',
                'due_date': '2027-02-20T18:45',
                'priority': Task.PRIORITY_LOW,
                'completed': 'on',
            },
        )

        self.assertRedirects(response, reverse('tasks:list'))
        self.alice_task.refresh_from_db()
        self.assertEqual(self.alice_task.title, 'Обновлённая задача')
        self.assertEqual(self.alice_task.description, 'Новое описание')
        self.assertEqual(self.alice_task.priority, Task.PRIORITY_LOW)
        self.assertTrue(self.alice_task.completed)
        self.assertEqual(self.alice_task.owner, self.alice)
        self.assertEqual(
            timezone.localtime(self.alice_task.due_date).strftime('%Y-%m-%d %H:%M'),
            '2027-02-20 18:45',
        )

    def test_edit_form_renders_due_date_as_datetime_local_value(self):
        self.alice_task.due_date = timezone.make_aware(
            datetime(2027, 1, 15, 10, 30),
            timezone.get_current_timezone(),
        )
        self.alice_task.save(update_fields=['due_date'])

        self.client.force_login(self.alice)
        response = self.client.get(
            reverse('tasks:edit', args=[self.alice_task.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="2027-01-15T10:30"')

    def test_edit_foreign_task_returns_404_and_does_not_change_it(self):
        self.client.force_login(self.alice)
        edit_url = reverse('tasks:edit', args=[self.bob_task.id])

        self.assertEqual(self.client.get(edit_url).status_code, 404)

        response = self.client.post(
            edit_url,
            {
                'title': 'Взломанная задача',
                'description': '',
                'due_date': '',
                'priority': Task.PRIORITY_LOW,
                'completed': 'on',
            },
        )
        self.assertEqual(response.status_code, 404)

        self.bob_task.refresh_from_db()
        self.assertEqual(self.bob_task.title, 'Задача Боба')
        self.assertEqual(self.bob_task.priority, Task.PRIORITY_NORMAL)
        self.assertFalse(self.bob_task.completed)

    def test_edit_missing_task_returns_404(self):
        self.client.force_login(self.alice)
        url = reverse('tasks:edit', args=[999999])

        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.post(
                url,
                {
                    'title': 'Несуществующая задача',
                    'description': '',
                    'due_date': '',
                    'priority': Task.PRIORITY_NORMAL,
                },
            ).status_code,
            404,
        )

    def test_edit_with_invalid_due_date_shows_form_error(self):
        self.client.force_login(self.alice)
        edit_url = reverse('tasks:edit', args=[self.alice_task.id])
        initial_title = self.alice_task.title

        response = self.client.post(
            edit_url,
            {
                'title': 'Не должно сохраниться',
                'description': '',
                'due_date': '2027-99-99T99:99',
                'priority': Task.PRIORITY_LOW,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('due_date', response.context['form'].errors)
        self.assertContains(response, 'Введите корректные дату и время')

        self.alice_task.refresh_from_db()
        self.assertEqual(self.alice_task.title, initial_title)
        self.assertEqual(self.alice_task.priority, Task.PRIORITY_HIGH)

    # --- Удаление ---

    def test_delete_own_task_requires_confirmation_and_post(self):
        self.client.force_login(self.alice)
        delete_url = reverse('tasks:delete', args=[self.alice_task.id])

        response = self.client.get(delete_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Удалить задачу')
        self.assertContains(response, 'Да, удалить задачу')
        self.assertTrue(Task.objects.filter(pk=self.alice_task.pk).exists())

        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse('tasks:list'))
        self.assertFalse(Task.objects.filter(pk=self.alice_task.pk).exists())

    def test_delete_get_does_not_delete_task(self):
        self.client.force_login(self.alice)
        delete_url = reverse('tasks:delete', args=[self.alice_task.id])

        response = self.client.get(delete_url)

        self.assertNotEqual(response.status_code, 302)
        self.assertTrue(Task.objects.filter(pk=self.alice_task.pk).exists())

    def test_delete_foreign_task_returns_404_and_keeps_it(self):
        self.client.force_login(self.alice)
        delete_url = reverse('tasks:delete', args=[self.bob_task.id])

        self.assertEqual(self.client.get(delete_url).status_code, 404)
        self.assertEqual(self.client.post(delete_url).status_code, 404)
        self.assertTrue(Task.objects.filter(pk=self.bob_task.pk).exists())

    def test_delete_missing_task_returns_404(self):
        self.client.force_login(self.alice)
        url = reverse('tasks:delete', args=[999999])

        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 404)

    # --- Переключение состояния ---

    def test_toggle_changes_state_and_can_return_task_to_work(self):
        self.client.force_login(self.alice)
        toggle_url = reverse('tasks:toggle', args=[self.alice_task.id])

        response = self.client.post(toggle_url)
        self.assertRedirects(response, reverse('tasks:list'))
        self.alice_task.refresh_from_db()
        self.assertTrue(self.alice_task.completed)

        response = self.client.post(toggle_url)
        self.assertRedirects(response, reverse('tasks:list'))
        self.alice_task.refresh_from_db()
        self.assertFalse(self.alice_task.completed)

    def test_toggle_requires_post(self):
        self.client.force_login(self.alice)
        toggle_url = reverse('tasks:toggle', args=[self.alice_task.id])

        response = self.client.get(toggle_url)

        self.assertEqual(response.status_code, 405)
        self.alice_task.refresh_from_db()
        self.assertFalse(self.alice_task.completed)

    def test_toggle_foreign_task_returns_404_and_keeps_state(self):
        self.client.force_login(self.alice)
        toggle_url = reverse('tasks:toggle', args=[self.bob_task.id])

        self.assertEqual(self.client.get(toggle_url).status_code, 404)
        self.assertEqual(self.client.post(toggle_url).status_code, 404)
        self.bob_task.refresh_from_db()
        self.assertFalse(self.bob_task.completed)

    def test_toggle_missing_task_returns_404(self):
        self.client.force_login(self.alice)
        url = reverse('tasks:toggle', args=[999999])

        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 404)

    # --- CSRF, вход, регистрация и выход ---

    def test_post_actions_are_protected_by_csrf(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.alice)

        response = csrf_client.post(
            reverse('tasks:toggle', args=[self.alice_task.id]),
        )
        self.assertEqual(response.status_code, 403)
        self.alice_task.refresh_from_db()
        self.assertFalse(self.alice_task.completed)

        response = csrf_client.post(
            reverse('tasks:delete', args=[self.alice_task.id]),
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Task.objects.filter(pk=self.alice_task.pk).exists())

        response = csrf_client.post(reverse('users:logout'))
        self.assertEqual(response.status_code, 403)
        self.assertIn('_auth_user_id', csrf_client.session)

    def test_login_with_next_redirects_to_tasks(self):
        response = self.client.post(
            f'{reverse("users:login")}?next={reverse("tasks:list")}',
            {
                'username': 'alice',
                'password': STRONG_PASSWORD,
                'next': reverse('tasks:list'),
            },
        )
        self.assertRedirects(response, reverse('tasks:list'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_register_creates_user_and_logs_in(self):
        response = self.client.post(
            reverse('users:register'),
            {
                'username': 'new_user',
                'password1': STRONG_PASSWORD,
                'password2': STRONG_PASSWORD,
            },
        )
        self.assertRedirects(response, reverse('tasks:list'))
        self.assertTrue(User.objects.filter(username='new_user').exists())
        self.assertIn('_auth_user_id', self.client.session)

    def test_logout_only_works_via_post(self):
        self.client.force_login(self.alice)
        logout_url = reverse('users:logout')

        response = self.client.get(logout_url)
        self.assertEqual(response.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

        response = self.client.post(logout_url)
        self.assertRedirects(response, reverse('tasks:home'))
        self.assertNotIn('_auth_user_id', self.client.session)
