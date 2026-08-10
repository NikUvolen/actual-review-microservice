from datetime import datetime, timezone
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError

from common_parser.parsing.exceptions import InvalidSourceUrlError
from common_parser.parsing.video.clients import VKVideoClient
from common_parser.parsing.video.dto import ParsedVideo, VideoParseResult
from common_parser.parsing.video.providers.base import BaseVideoParser
from common_parser.validators import extract_vk_video_screen_name


class VKVideoParser(BaseVideoParser):
    provider = 'vk'
    max_videos = 30
    max_clips = 50

    def __init__(self, client: VKVideoClient | None = None):
        self.client = client or VKVideoClient(settings.VK_API_ACCESS_TOKEN)

    def _extract_screen_name(self, source_url: str) -> str:
        try:
            return extract_vk_video_screen_name(source_url)
        except ValidationError as exc:
            raise InvalidSourceUrlError(str(exc)) from exc

    @staticmethod
    def _parse_datetime(value: Any) -> datetime | None:
        if not isinstance(value, int):
            return None
        return datetime.fromtimestamp(value, tz=timezone.utc)

    @staticmethod
    def _parse_count(value: Any) -> int | None:
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _parse_thumbnail(raw_video: dict[str, Any]) -> str | None:
        images = raw_video.get('image') or []
        if isinstance(images, list):
            image_urls = [
                image.get('url')
                for image in images
                if isinstance(image, dict) and image.get('url')
            ]
            if image_urls:
                return str(image_urls[-1])

        for key in ('photo_1280', 'photo_800', 'photo_640', 'photo_320', 'photo_130'):
            if url := raw_video.get(key):
                return str(url)
        return None

    @staticmethod
    def _parse_video_url(raw_video: dict[str, Any], owner_id: int) -> str:
        if player_url := raw_video.get('player'):
            return str(player_url)
        video_id = raw_video.get('id')
        return f'https://vk.com/video{owner_id}_{video_id}'

    def _parse_video(
        self,
        raw_video: dict[str, Any],
        owner_id: int,
        author: str,
    ) -> ParsedVideo | None:
        video_id = raw_video.get('id')
        if video_id is None:
            return None

        content_type = 'clip' if raw_video.get('is_short') in (1, True) else 'video'
        likes = raw_video.get('likes')
        if isinstance(likes, dict):
            likes = likes.get('count')
        comments = raw_video.get('comments')
        if isinstance(comments, dict):
            comments = comments.get('count')

        return ParsedVideo(
            external_id=str(video_id),
            content_type=content_type,
            url=self._parse_video_url(raw_video, owner_id),
            title=str(raw_video.get('title') or ''),
            description=str(raw_video.get('description') or ''),
            author=author,
            duration_seconds=self._parse_count(raw_video.get('duration')),
            preview_url=self._parse_thumbnail(raw_video),
            published_date=self._parse_datetime(raw_video.get('date')),
            view_count=self._parse_count(raw_video.get('views')),
            like_count=self._parse_count(likes),
            comment_count=self._parse_count(comments),
        )

    def parse(self, source_url: str) -> VideoParseResult:
        screen_name = self._extract_screen_name(source_url)
        owner_id = self.client.resolve_owner_id(screen_name)
        raw_videos = self.client.get_videos(
            owner_id,
            limit=self.max_videos + self.max_clips,
        )

        videos: list[ParsedVideo] = []
        video_count = 0
        clip_count = 0
        for raw_video in raw_videos:
            video = self._parse_video(raw_video, owner_id, screen_name)
            if video is None:
                continue
            if video.content_type == 'clip':
                if clip_count >= self.max_clips:
                    continue
                clip_count += 1
            else:
                if video_count >= self.max_videos:
                    continue
                video_count += 1
            videos.append(video)

        return VideoParseResult(
            provider=self.provider,
            source_url=source_url,
            source_title=screen_name,
            external_playlist_id=str(owner_id),
            videos=videos,
        )
