# SubControl (Трекер подписок)

Веб-приложение для учёта подписок, контроля расходов и email-напоминаний перед списанием.

## Стек

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2.0, SQLite
- **Frontend:** HTML5, Bootstrap 5, JavaScript
- **Фоновые задачи:** APScheduler
- **Email:** SMTP (aiosmtplib)

## Быстрый старт

```bash
cd subcontrol
pip install -r requirements.txt
python main.py
```

Приложение будет доступно по адресу: http://127.0.0.1:8000

- Swagger API: http://127.0.0.1:8000/docs
- Регистрация: http://127.0.0.1:8000/register

## Структура проекта

```
subcontrol/
├── main.py              # Точка входа
├── config.py            # Конфигурация из .env
├── database/            # Подключение к БД
├── models/              # SQLAlchemy модели
├── routes/              # HTTP маршруты и API
├── services/            # Бизнес-логика
├── scheduler/           # APScheduler задачи
├── templates/           # Jinja2 шаблоны
└── static/              # CSS и JS
```

## API

| Метод | Путь | Описание |
|-------|------|----------|
| POST | /register | Регистрация |
| POST | /login | Вход |
| POST | /logout | Выход |
| GET | /dashboard | Dashboard |
| GET | /subscriptions | Список подписок (JSON) |
| POST | /subscriptions | Создать подписку |
| PUT | /subscriptions/{id} | Обновить подписку |
| DELETE | /subscriptions/{id} | Удалить подписку |

## Конфигурация

Скопируйте `.env.example` в `.env` и настройте параметры:

```env
SECRET_KEY=your-secret-key
DATABASE_URL=sqlite:///./subcontrol.db
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=user@example.com
SMTP_PASSWORD=password
DEFAULT_NOTIFY_BEFORE_DAYS=2
```

Если SMTP не настроен, уведомления выводятся в консоль сервера.

## Уведомления

Планировщик запускается ежедневно (по умолчанию в 09:00) и отправляет email за 2 дня до списания.
# subcontrol
