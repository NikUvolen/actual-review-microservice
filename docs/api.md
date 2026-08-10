# Эндпоинты и фильтры

Базовый префикс прикладного API: `/api/v1/`. Все перечисленные endpoints требуют
аутентификацию.

## Организация и филиалы

| Метод | Endpoint | Назначение |
|---|---|---|
| `GET` | `/organization/` | Получить свою организацию |
| `PUT`, `PATCH` | `/organization/` | Изменить название или ИНН |
| `GET` | `/branches/` | Получить активные филиалы |
| `POST` | `/branches/` | Создать филиал |
| `GET` | `/branches/{id}/` | Получить филиал |
| `PUT`, `PATCH` | `/branches/{id}/` | Изменить филиал |
| `DELETE` | `/branches/{id}/` | Мягко удалить филиал |

При создании филиала передаются только `city` и `address`. Организация берется
из текущего пользователя.

## Источники отзывов

| Метод | Endpoint | Назначение |
|---|---|---|
| `GET` | `/branches/{branch_id}/providers/` | Источники филиала |
| `POST` | `/branches/{branch_id}/providers/` | Создать источник и запустить первичный парсинг |
| `GET` | `/branch-providers/{id}/` | Получить источник |
| `PUT`, `PATCH` | `/branch-providers/{id}/` | Изменить источник |
| `DELETE` | `/branch-providers/{id}/` | Деактивировать источник |
| `POST` | `/branch-providers/{id}/parse/` | Поставить парсинг в очередь |

Ответ создания источника содержит объект `provider`, `task_id` и статус
`PENDING`. Если постановка в очередь не удалась, источник остается созданным,
`task_id` равен `null`, а статус — `NOT_STARTED`.

## Статус задачи

```http
GET /parsing-tasks/{task_id}/
```

Ответ содержит `task_id`, Celery-статус и `result` для успешно завершенной
задачи. Типичные статусы: `PENDING`, `STARTED`, `RETRY`, `SUCCESS`, `FAILURE`.

## Отзывы

```http
GET /branches/{branch_id}/reviews/
GET /branch-providers/{branch_provider_id}/reviews/
```

Общий ответ пагинации содержит `count`, `next`, `previous`, `results`, а также
сводку по провайдерам, режим и сортировку.

### Общая выдача филиала

| Параметр | Значения | По умолчанию |
|---|---|---|
| `provider` | `2gis`, `vlru`, `yandex` | все доступные |
| `date_from` | `YYYY-MM-DD` | не задан |
| `date_to` | `YYYY-MM-DD` | не задан |
| `ordering` | `-published_date`, `published_date`, `-rating`, `rating` | `-published_date` |
| `mode` | `standard`, `interleave` | `standard` |
| `interleave_size` | 1–100 | 1 для `interleave` |
| `provider_order` | коды через запятую | `2gis,yandex,google,vlru` с учетом доступных |
| `page` | номер страницы | 1 |
| `page_size` | 1–100 | 20 |

Пример чередования по два отзыва:

```http
GET /api/v1/branches/1/reviews/?mode=interleave&interleave_size=2&provider_order=yandex,2gis&page_size=20
```

Сначала идут два отзыва Яндекса, затем два 2GIS и так далее. Провайдеры филиала,
не перечисленные в `provider_order`, добавляются после явно заданных. Провайдеры,
которых нет у филиала, игнорируются.

### Выдача одного источника

Поддерживает `date_from`, `date_to`, `ordering` только по дате, `page` и
`page_size`. Параметры чередования и выбора провайдера возвращают `400`.

## Источники видео и видео

| Метод | Endpoint | Назначение |
|---|---|---|
| `GET`, `POST` | `/playlists/` | Список и подключение каналов |
| `GET`, `PUT`, `PATCH`, `DELETE` | `/playlists/{id}/` | Управление источником |
| `GET` | `/playlists/{playlist_id}/videos/` | Видео одного источника |
| `GET` | `/videos/` | Все видео организации |

Создание Playlist сразу запускает фоновый parser и возвращает `playlist`,
`task_id`, `status`.

Параметры видео:

| Параметр | Значения |
|---|---|
| `playlist` | ID Playlist, только для `/videos/` |
| `provider` | `youtube` или `vk`, только для `/videos/` |
| `content_type` | `video`, `clip` |
| `date_from`, `date_to` | `YYYY-MM-DD` |
| `ordering` | дата, просмотры или лайки в прямом/обратном порядке |
| `page`, `page_size` | страница и размер 1–50 |

Актуальная машинно-читаемая схема доступна через Swagger JSON:
`/swagger.json`.
