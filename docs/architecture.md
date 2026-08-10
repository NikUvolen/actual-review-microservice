# Компоненты и потоки данных

## Общая схема

```text
API client
    |
    v
Nginx -> Gunicorn -> Django REST Framework
                       |            |
                       |            +-> PostgreSQL
                       |
                       +-> ParsingOrchestrator -> Redis -> Celery worker
                                                        |
                                                        v
                                               Application services
                                                        |
                                      +-----------------+-----------------+
                                      |                                   |
                               provider parser                     ingestion service
                                      |                                   |
                               external service                       PostgreSQL
```

Celery Beat не выполняет парсинг самостоятельно. По расписанию он запускает
задачу-диспетчер, которая находит источники и ставит отдельную задачу для каждого
из них в Redis.

## Слои

### API

Модули `common_parser/views`, `serializers` и `urls.py`:

- принимают и валидируют HTTP-запросы;
- ограничивают выборки организацией текущего пользователя;
- сериализуют модели;
- запускают прикладные сценарии;
- не содержат логику разбора внешних форматов.

### Application services

Каталог `common_parser/services`:

- `ReviewParsingService` выбирает parser отзывов и передает результат в
  `ReviewIngestionService`;
- `VideoParsingService` выполняет аналогичный сценарий для видео;
- `ParsingOrchestrator` выбирает sync/async запуск и ставит Celery-задачи;
- `ReviewsQueryService` применяет фильтры и режим чередования провайдеров;
- `http_client` задает общие правила HTTP-запросов.

### Parsing

Каталог `common_parser/parsing` разделен на:

- `clients` — HTTP-запросы и получение сырых данных;
- `providers` — преобразование ответа провайдера в `ParseResult`;
- `dto.py` — единый контракт результата;
- `ingestion.py` — дедупликация и запись в БД;
- `video` — аналогичный pipeline видеохостингов.

### Infrastructure

- PostgreSQL хранит прикладные данные и результаты Celery;
- Redis используется как broker;
- Celery worker выполняет сетевой парсинг вне HTTP-запроса;
- Celery Beat отвечает за расписание;
- Nginx отдает static и проксирует запросы в Gunicorn.

## Поток парсинга отзывов

```text
BranchProvider
 -> ParsingOrchestrator
 -> parse_branch_reviews_async
 -> ReviewParsingService
 -> BaseReviewParser implementation
 -> provider client
 -> ParseResult
 -> ReviewIngestionService
 -> ProviderStat + Review + ReviewMedia
```

## Поток парсинга видео

```text
Playlist
 -> ParsingOrchestrator
 -> parse_playlist_videos_async
 -> VideoParsingService
 -> YouTubeParser / VKVideoParser
 -> provider client(s)
 -> VideoParseResult
 -> VideoIngestionService
 -> Playlist + Video
```

Для YouTube используются `YouTubeTabClient` и `YouTubeClient`. Для VK Video
`VKVideoClient` сначала преобразует screen name в `owner_id` через
`utils.resolveScreenName`, затем получает ролики через `video.get`.

## Обработка ошибок

Временные сетевые ошибки (`ProviderRequestError`, timeout и connection error)
повторяются Celery до трех раз с задержкой 60 секунд. Ошибки URL, неподдерживаемый
провайдер и ошибки структуры ответа не повторяются автоматически, потому что
новая попытка без изменения входных данных обычно не поможет.

Синхронный запуск из Django Admin разрешен только при `DEBUG=True`.
