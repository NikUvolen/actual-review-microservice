# Быстрый старт

Самый воспроизводимый способ запуска проекта — Docker Compose. Он поднимает
PostgreSQL, Redis, Django/Gunicorn, Celery worker, Celery Beat и Nginx.

## Требования

- Docker Engine с Compose plugin;
- свободный порт `80`;
- API-ключ 2GIS;
- API-ключ YouTube Data API для парсинга YouTube;
- access token VK API для парсинга VK Video.

## Настройка окружения

Создайте локальный файл переменных:

```bash
cp .env_example .env
```

Обязательно измените:

```dotenv
DJANGO_SECRET_KEY=<long-random-secret>
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1

DB_NAME=parser_microservice
DB_USER=parser_user
DB_PASSWORD=<strong-password>

TWOGIS_API_KEY=<2gis-api-key>
YOUTUBE_API_KEY=<youtube-data-api-key>
VK_API_ACCESS_TOKEN=<vk-api-access-token>
```

Не добавляйте `.env` в Git.

## Запуск

```bash
docker compose up -d --build
```

Миграции и `collectstatic` выполняются автоматически при запуске контейнера
`web`.

Проверьте состояние:

```bash
docker compose ps
docker compose logs --tail=100 web celery celery_beat
```

## Создание администратора

```bash
docker compose exec web python manage.py createsuperuser
```

После запуска доступны:

- приложение: `http://127.0.0.1/`;
- Django Admin: `http://127.0.0.1/admin/`;
- Swagger: `http://127.0.0.1/swagger/`;
- ReDoc: `http://127.0.0.1/redoc/`.

## Первый запрос

Получите JWT:

```bash
curl -X POST http://127.0.0.1/api/auth/token/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"your-password"}'
```

Используйте поле `access`:

```bash
curl http://127.0.0.1/api/v1/organization/ \
  -H 'Authorization: Bearer <access-token>'
```

Для прикладных API у пользователя должна существовать связанная
`Organization`. Ее можно создать через Django Admin.
