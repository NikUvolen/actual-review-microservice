# Парсинг видео

## Поддерживаемый источник

Поддерживаются следующие источники.

YouTube-канал с URL строго следующего вида:

```text
https://www.youtube.com/@channel/videos
```

VK Video с URL публичного владельца:

```text
https://vkvideo.ru/@channel
https://vk.com/channel
```

Для YouTube требуется `YOUTUBE_API_KEY` с доступом к YouTube Data API v3.
Для VK Video требуется `VK_API_ACCESS_TOKEN`.

## Pipeline

1. `YouTubeParser` валидирует URL и извлекает handle.
2. `YouTubeClient` получает канал и uploads-playlist ID через YouTube Data API.
3. `YouTubeTabClient` с помощью `yt-dlp` отдельно читает вкладки `/videos` и
   `/shorts`.
4. ID Shorts исключаются из списка обычных видео.
5. `YouTubeClient` пакетами до 50 ID получает метаданные `videos.list`.
6. Прямые эфиры и запланированные трансляции исключаются.
7. `VideoIngestionService` создает новые записи, обновляет существующие и удаляет
   устаревшие.

Для VK Video pipeline выполняется так:

1. `VKVideoParser` валидирует URL и извлекает screen name.
2. `VKVideoClient` получает числовой `owner_id` через `utils.resolveScreenName`.
3. `VKVideoClient` запрашивает до 80 роликов через `video.get`.
4. Метаданные нормализуются в общий `ParsedVideo`.
5. Поле `is_short=1`, если оно присутствует в ответе VK, означает `clip`.
   При отсутствии поля ролик считается обычным `video`.

## Лимиты

Для каждого отдельного Playlist сохраняются:

- 30 последних обычных видео;
- 50 последних клипов (`content_type=clip`).

Лимит применяется независимо для каждого Playlist. Поэтому видео YouTube и VK
не удаляют друг друга, даже если принадлежат одной организации.

Если parser вернул пустой список, ingestion не удаляет существующие видео. Это
защищает данные от массовой потери при временном изменении страницы или сбое
внешнего сервиса.

## Запуски

- создание Playlist через API ставит первичный парсинг в очередь;
- Celery Beat запускает все поддерживаемые Playlist по пятницам в 06:00;
- синхронный и асинхронный запуск доступны кнопками Django Admin;
- синхронный запуск разрешен только при `DEBUG=True`.

Отдельного публичного endpoint ручного запуска Playlist сейчас нет.
