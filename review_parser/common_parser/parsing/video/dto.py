from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ParsedVideo:
    external_id: str
    content_type: str
    url: str
    title: str
    description: str
    author: str | None
    duration_seconds: int | None
    preview_url: str | None
    published_date: datetime | None
    view_count: int | None
    like_count: int | None
    comment_count: int | None


@dataclass(frozen=True, slots=True)
class VideoParseResult:
    provider: str
    source_url: str
    source_title: str | None
    external_playlist_id: str
    videos: list[ParsedVideo]
