from datetime import datetime
from typing import Any
from urllib.parse import unquote, urlsplit

import isodate
from django.conf import settings
from django.core.exceptions import ValidationError

from common_parser.parsing.exceptions import InvalidSourceUrlError
from common_parser.parsing.video.clients import YouTubeClient, YouTubeTabClient
from common_parser.parsing.video.dto import ParsedVideo, VideoParseResult
from common_parser.parsing.video.providers.base import BaseVideoParser
from common_parser.validators import validate_youtube_channel_url


class YouTubeParser(BaseVideoParser):
    provider = 'youtube'
    max_videos = 30
    max_clips = 50

    def __init__(
        self,
        client: YouTubeClient | None = None,
        tab_client: YouTubeTabClient | None = None,
    ):
        self.client = client or YouTubeClient(settings.YOUTUBE_API_KEY)
        self.tab_client = tab_client or YouTubeTabClient()

    def _extract_handle(self, source_url: str) -> str:
        try:
            validate_youtube_channel_url(source_url)
        except ValidationError as exc:
            raise InvalidSourceUrlError(str(exc)) from exc

        path_parts = urlsplit(source_url).path.strip('/').split('/')
        handle = unquote(path_parts[0])
        if not handle.startswith('@') or len(handle) == 1:
            raise InvalidSourceUrlError('Cannot extract YouTube channel handle.')
        return handle

    def _parse_datetime(self, value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            return None

    def _parse_duration(self, value: str | None) -> int | None:
        if not value:
            return None
        try:
            return int(isodate.parse_duration(value).total_seconds())
        except (TypeError, ValueError, isodate.ISO8601Error):
            return None

    def _parse_count(self, value: Any) -> int | None:
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _parse_thumbnail(self, snippet: dict[str, Any]) -> str | None:
        thumbnails = snippet.get('thumbnails') or {}
        for size in ('maxres', 'standard', 'high', 'medium', 'default'):
            if url := (thumbnails.get(size) or {}).get('url'):
                return url
        return None

    def _parse_video(
        self,
        raw_video: dict[str, Any],
        content_type: str,
    ) -> ParsedVideo:
        video_id = str(raw_video['id'])
        snippet = raw_video.get('snippet') or {}
        content_details = raw_video.get('contentDetails') or {}
        statistics = raw_video.get('statistics') or {}

        return ParsedVideo(
            external_id=video_id,
            content_type=content_type,
            url=f'https://www.youtube.com/watch?v={video_id}',
            title=snippet.get('title') or '',
            description=snippet.get('description') or '',
            author=snippet.get('channelTitle'),
            duration_seconds=self._parse_duration(content_details.get('duration')),
            preview_url=self._parse_thumbnail(snippet),
            published_date=self._parse_datetime(snippet.get('publishedAt')),
            view_count=self._parse_count(statistics.get('viewCount')),
            like_count=self._parse_count(statistics.get('likeCount')),
            comment_count=self._parse_count(statistics.get('commentCount')),
        )

    def parse(self, source_url: str) -> VideoParseResult:
        handle = self._extract_handle(source_url)
        channel = self.client.get_channel(handle)
        uploads_playlist_id = (
            channel.get('contentDetails', {})
            .get('relatedPlaylists', {})
            .get('uploads')
        )
        if not uploads_playlist_id:
            raise InvalidSourceUrlError('YouTube channel has no uploads playlist.')

        clip_ids = self.tab_client.get_video_ids(
            source_url,
            tab='shorts',
            limit=self.max_clips,
        )
        clip_id_set = set(clip_ids)
        video_ids = [
            video_id
            for video_id in self.tab_client.get_video_ids(
                source_url,
                tab='videos',
                limit=self.max_videos + self.max_clips,
            )
            if video_id not in clip_id_set
        ][:self.max_videos]
        content_types = {
            **dict.fromkeys(video_ids, 'video'),
            **dict.fromkeys(clip_ids, 'clip'),
        }
        raw_videos = self.client.get_videos(video_ids + clip_ids)
        videos = [
            self._parse_video(raw_video, content_types[str(raw_video['id'])])
            for raw_video in raw_videos
            if (
                (raw_video.get('snippet') or {}).get('liveBroadcastContent')
                not in {'upcoming', 'live'}
            )
        ]

        return VideoParseResult(
            provider=self.provider,
            source_url=source_url,
            source_title=(channel.get('snippet') or {}).get('title'),
            external_playlist_id=str(uploads_playlist_id),
            videos=videos,
        )
