from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from common_parser.models import Playlist, Video
from common_parser.parsing.video.dto import VideoParseResult


@dataclass(frozen=True, slots=True)
class VideoIngestionResult:
    parsed_count: int
    created_count: int
    updated_count: int
    deleted_count: int


class VideoIngestionService:
    update_fields = (
        'url',
        'title',
        'description',
        'author',
        'duration_seconds',
        'preview_url',
        'published_date',
        'view_count',
        'like_count',
        'comment_count',
    )

    @transaction.atomic
    def save(
        self,
        playlist: Playlist,
        result: VideoParseResult,
    ) -> VideoIngestionResult:
        incoming_videos = {
            parsed_video.external_id: parsed_video
            for parsed_video in result.videos
        }
        existing_videos = {
            video.external_id: video
            for video in Video.objects.filter(
                playlist=playlist,
                external_id__in=incoming_videos,
            )
        }

        videos_to_create: list[Video] = []
        videos_to_update: list[Video] = []

        for external_id, parsed_video in incoming_videos.items():
            video = existing_videos.get(external_id)
            if video is None:
                videos_to_create.append(
                    Video(
                        playlist=playlist,
                        external_id=external_id,
                        url=parsed_video.url,
                        title=parsed_video.title,
                        description=parsed_video.description,
                        author=parsed_video.author,
                        duration_seconds=parsed_video.duration_seconds,
                        preview_url=parsed_video.preview_url,
                        published_date=parsed_video.published_date,
                        view_count=parsed_video.view_count,
                        like_count=parsed_video.like_count,
                        comment_count=parsed_video.comment_count,
                    )
                )
                continue

            for field in self.update_fields:
                setattr(video, field, getattr(parsed_video, field))
            videos_to_update.append(video)

        Video.objects.bulk_create(videos_to_create)
        if videos_to_update:
            Video.objects.bulk_update(videos_to_update, self.update_fields)

        deleted_count, _ = (
            Video.objects
            .filter(playlist=playlist)
            .exclude(external_id__in=incoming_videos)
            .delete()
        )

        playlist.title = result.source_title
        playlist.external_playlist_id = result.external_playlist_id
        playlist.last_parse_time = timezone.now()
        playlist.save(
            update_fields=(
                'title',
                'external_playlist_id',
                'last_parse_time',
            )
        )

        return VideoIngestionResult(
            parsed_count=len(result.videos),
            created_count=len(videos_to_create),
            updated_count=len(videos_to_update),
            deleted_count=deleted_count,
        )
