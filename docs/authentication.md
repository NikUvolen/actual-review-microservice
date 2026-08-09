# Аутентификация и доступ

## JWT

В production все прикладные API используют JWT.

Получение пары токенов:

```http
POST /api/auth/token/
Content-Type: application/json

{
  "username": "client",
  "password": "password"
}
```

Обновление access-токена:

```http
POST /api/auth/token/refresh/
Content-Type: application/json

{
  "refresh": "<refresh-token>"
}
```

Защищенный запрос:

```http
Authorization: Bearer <access-token>
```

## Session Authentication в разработке

При `DJANGO_DEBUG=True` дополнительно включены Django Session и Basic
Authentication. Swagger показывает кнопку входа через `/api-auth/login/`, что
позволяет тестировать API без постоянного ввода JWT.

Session endpoints и debug toolbar не подключаются в production.

## Изоляция организаций

Каждый пользователь связан ровно с одной `Organization`. QuerySet всех CRUD,
отзывов и видео ограничивается этой организацией. Обращение к чужому объекту
возвращает `404`, не раскрывая факт его существования.

Публичная регистрация не реализована. Пользователя и организацию создает
администратор.

## Права администратора

Django Admin предназначен для сотрудников сервиса. В `DEBUG=True` администратор
может запускать parser синхронно или через Celery. В production синхронный запуск
запрещен на уровне `ParsingOrchestrator`.
