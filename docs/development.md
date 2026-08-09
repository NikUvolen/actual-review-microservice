# Локальная разработка

## Требования

- Python 3.12;
- uv;
- PostgreSQL;
- Redis;
- Node.js 22+ только для локальной сборки документации.

## Установка

```bash
uv sync
cp .env_example .env
```

Для запуска Django вне Docker укажите `DB_HOST=localhost` и
`CELERY_BROKER_URL=redis://localhost:6379/0`.

Поднять только инфраструктуру можно командой:

```bash
docker compose up -d db redis
```

Примените миграции и запустите сервер:

```bash
uv run python review_parser/manage.py migrate
uv run python review_parser/manage.py runserver
```

## Celery

Запускайте worker и beat из каталога с `manage.py`:

```bash
cd review_parser
uv run celery -A review_parser worker -l info --concurrency=1
```

В отдельном терминале:

```bash
cd review_parser
uv run celery -A review_parser beat -l info
```

## Тесты

Из корня проекта:

```bash
uv run pytest
```

Полезные проверки перед коммитом:

```bash
uv run python review_parser/manage.py check
git diff --check
```

Тесты внешних клиентов используют mock-ответы и не должны зависеть от
доступности провайдеров.

## Структура приложения

```text
review_parser/common_parser/
  models.py
  tasks.py
  views/
  serializers/
  services/
  parsing/
    clients/
    providers/
    video/
  tests/
```

При добавлении нового провайдера создайте client, parser, DTO-преобразование и
тесты, затем зарегистрируйте parser в соответствующем application service.

## Сборка документации

Установите Diplodoc CLI:

```bash
npm i @diplodoc/cli -g
```

Соберите документацию:

```bash
yfm build -i ./docs -o ./docs/_build
```

Для локального просмотра:

```bash
npx http-server ./docs/_build -p 5005
```

Каталог `docs/_build` является генерируемым и не коммитится.
