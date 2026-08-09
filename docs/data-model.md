# Модель данных

## Связи

```text
User 1 --- 1 Organization
Organization 1 --- N Branch
Branch 1 --- N BranchProvider
BranchProvider 1 --- 1 ProviderStat
BranchProvider 1 --- N Review
Review 1 --- N ReviewMedia

Organization 1 --- N Playlist
Playlist 1 --- N Video
```

## Organization

Организация принадлежит одному Django-пользователю. `inn` обязателен и уникален.
Связь `OneToOne` является границей доступа: API выбирает данные через организацию
текущего пользователя.

## Branch

Филиал содержит город, адрес и признак активности. Пара
`organization + address` уникальна. Удаление через API мягкое: `is_active`
переводится в `False`, источники филиала также деактивируются.

## BranchProvider

Описывает один источник отзывов филиала:

- `provider` — код платформы;
- `source_url` — URL карточки компании;
- `external_place_id` — внешний идентификатор объекта, если он был определен;
- `is_active` — участвует ли источник в API и расписании;
- `last_parse_date` — время успешного запуска.

Уникальна комбинация `branch + provider + source_url`.

## ProviderStat

Хранит актуальную статистику источника:

- средний внешний рейтинг;
- время последнего обновления статистики.

Количество отзывов в локальной БД вычисляется запросом и отдельно не хранится.

## Review и ReviewMedia

`Review` содержит нормализованные данные автора, рейтинг, текст, дату, внешний ID
и ссылку на оригинал. `ReviewMedia` хранит ссылки на приложенные фото, видео или
другие медиа.

Дедупликация защищена ограничениями БД:

- `provider + external_review_id`, если внешний ID существует;
- `provider + content_hash` для всех отзывов.

`content_hash` — SHA-256. При наличии внешнего ID хеш строится из него, иначе из
автора, рейтинга, даты, текста и URL отзыва.

## Playlist и Video

`Playlist` — источник видео организации, сейчас YouTube-канал. Поле
`external_playlist_id` хранит служебный uploads-playlist ID YouTube.

`Video` содержит:

- `content_type`: `video` или `clip`;
- внешний ID и URL;
- название, описание и автора;
- длительность и превью;
- дату публикации;
- просмотры, лайки и комментарии.

Уникальность контролируется комбинациями `playlist + external_id` и
`playlist + url`.
