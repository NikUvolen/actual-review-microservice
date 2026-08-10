# Развертывание

## Состав production-окружения

`docker-compose.yml` запускает:

- `db` — PostgreSQL 16;
- `redis` — broker Celery с AOF;
- `web` — Django под Gunicorn;
- `celery` — worker с `concurrency=1`;
- `celery_beat` — расписание;
- `nginx` — reverse proxy и static.

Данные PostgreSQL, Redis, расписание Beat, static и логи находятся в Docker
volumes.

## Подготовка сервера

Для текущей конфигурации достаточно Linux-сервера с 1 vCPU, 2 ГБ RAM и 25 ГБ
диска для тестовой эксплуатации. Для роста числа организаций нужно наблюдать за
CPU, RAM, временем очереди и объемом PostgreSQL.

Установите Docker Engine и Compose plugin, откройте SSH и HTTP/HTTPS в firewall.

## Развертывание

```bash
git clone https://github.com/NikUvolen/actual-review-microservice.git
cd actual-review-microservice
cp .env_example .env
```

Заполните `.env`, затем:

```bash
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
docker compose ps
```

## Обязательные production-настройки

```dotenv
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<long-random-secret>
DJANGO_ALLOWED_HOSTS=example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://example.com
DB_PASSWORD=<strong-password>
TWOGIS_API_KEY=<key>
YOUTUBE_API_KEY=<key>
VK_API_ACCESS_TOKEN=<key>
```

После настройки TLS включите:

```dotenv
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_SESSION_COOKIE_SECURE=True
DJANGO_CSRF_COOKIE_SECURE=True
DJANGO_SECURE_HSTS_SECONDS=31536000
```

Не включайте HSTS до проверки HTTPS: ошибочная конфигурация может сделать сайт
недоступным для браузеров.

## Обновление

```bash
git pull --ff-only
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 web celery celery_beat
```

Контейнер `web` применяет миграции перед запуском Gunicorn. Перед изменениями
схемы на рабочей БД сделайте резервную копию.

## GitHub Pages

Исходники Diplodoc находятся в `docs/`. Публикация оформляется отдельным workflow:

```text
push в master -> Diplodoc build -> GitHub Pages artifact -> deploy
```

В GitHub необходимо выбрать `Settings -> Pages -> Source -> GitHub Actions`.
Workflow публикации не входит в первоначальный коммит документации.
