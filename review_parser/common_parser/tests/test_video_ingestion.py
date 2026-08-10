from datetime import datetime, timedelta, timezone as dt_timezone

import pytest
from django.contrib.auth import get_user_model

from common_parser.models import Organization, Playlist, Video
from common_parser.parsing.video.dto import ParsedVideo, VideoParseResult
from common_parser.parsing.video.ingestion import VideoIngestionService


@pytest.fixture
def playlist() -> Playlist:
    user = get_user_model().objects.create_user(username='video-ingestion-user')
    organization = Organization.objects.create(
        user=user,
        name='Video organization',
        inn='1234567890',
    )
    return Playlist.objects.create(
        organization=organization,
        provider='youtube',
        source_url='https://www.youtube.com/@example/videos',
    )


def make_video(**overrides) -> ParsedVideo:
    values = {
        'external_id': 'video-1',
        'content_type': 'video',
        'url': 'https://www.youtube.com/watch?v=video-1',
        'title': 'Video 1',
        'description': 'Description',
        'author': 'Channel',
        'duration_seconds': 120,
        'preview_url': 'https://example.com/video-1.jpg',
        'published_date': datetime(2026, 8, 1, tzinfo=dt_timezone.utc),
        'view_count': 100,
        'like_count': 10,
        'comment_count': 2,
    }
    values.update(overrides)
    return ParsedVideo(**values)


def make_result(**overrides) -> VideoParseResult:
    values = {
        'provider': 'youtube',
        'source_url': 'https://www.youtube.com/@example/videos',
        'source_title': 'Example channel',
        'external_playlist_id': 'UU-example',
        'videos': [make_video()],
    }
    values.update(overrides)
    return VideoParseResult(**values)


@pytest.mark.django_db
def test_video_ingestion_creates_videos_and_updates_playlist(playlist):
    result = make_result(
        videos=[
            make_video(),
            make_video(
                external_id='video-2',
                url='https://www.youtube.com/watch?v=video-2',
                title='Video 2',
            ),
        ]
    )

    ingestion_result = VideoIngestionService().save(playlist, result)

    assert ingestion_result.parsed_count == 2
    assert ingestion_result.created_count == 2
    assert ingestion_result.updated_count == 0
    assert ingestion_result.deleted_count == 0
    assert Video.objects.filter(playlist=playlist).count() == 2

    video = Video.objects.get(playlist=playlist, external_id='video-1')
    assert video.title == 'Video 1'
    assert video.content_type == 'video'
    assert video.duration_seconds == 120
    assert video.view_count == 100
    assert video.like_count == 10
    assert video.comment_count == 2

    playlist.refresh_from_db()
    assert playlist.title == 'Example channel'
    assert playlist.external_playlist_id == 'UU-example'
    assert playlist.last_parse_time is not None


@pytest.mark.django_db
def test_video_ingestion_updates_existing_and_deletes_missing_video(playlist):
    existing = Video.objects.create(
        playlist=playlist,
        external_id='video-1',
        url='https://www.youtube.com/watch?v=video-1',
        title='Old title',
    )
    missing = Video.objects.create(
        playlist=playlist,
        external_id='old-video',
        url='https://www.youtube.com/watch?v=old-video',
        title='Removed from current channel result',
    )
    other_playlist = Playlist.objects.create(
        organization=playlist.organization,
        provider='youtube',
        source_url='https://www.youtube.com/@other/videos',
    )
    other_video = Video.objects.create(
        playlist=other_playlist,
        external_id='other-video',
        url='https://www.youtube.com/watch?v=other-video',
    )

    ingestion_result = VideoIngestionService().save(
        playlist,
        make_result(
            videos=[
                make_video(
                    title='New title',
                    view_count=999,
                    like_count=50,
                )
            ]
        ),
    )

    assert ingestion_result.created_count == 0
    assert ingestion_result.updated_count == 1
    assert ingestion_result.deleted_count == 1
    existing.refresh_from_db()
    assert existing.title == 'New title'
    assert existing.view_count == 999
    assert existing.like_count == 50
    assert not Video.objects.filter(pk=missing.pk).exists()
    assert Video.objects.filter(pk=other_video.pk).exists()


@pytest.mark.django_db
def test_video_ingestion_empty_result_preserves_existing_videos(playlist):
    existing = Video.objects.create(
        playlist=playlist,
        external_id='video-1',
        url='https://www.youtube.com/watch?v=video-1',
    )

    result = VideoIngestionService().save(
        playlist,
        make_result(videos=[]),
    )

    assert result.parsed_count == 0
    assert result.created_count == 0
    assert result.updated_count == 0
    assert result.deleted_count == 0
    assert Video.objects.filter(pk=existing.pk).exists()


@pytest.mark.django_db
def test_video_ingestion_enforces_limits_per_playlist_and_keeps_other_provider(
    playlist,
):
    vk_playlist = Playlist.objects.create(
        organization=playlist.organization,
        provider='vk',
        source_url='https://vkvideo.ru/@old_channel',
    )
    old_date = datetime(2025, 1, 1, tzinfo=dt_timezone.utc)
    Video.objects.bulk_create([
        Video(
            playlist=vk_playlist,
            external_id=f'old-video-{index}',
            content_type=Video.ContentType.VIDEO,
            url=f'https://www.youtube.com/watch?v=old-video-{index}',
            published_date=old_date + timedelta(minutes=index),
        )
        for index in range(20)
    ] + [
        Video(
            playlist=vk_playlist,
            external_id=f'old-clip-{index}',
            content_type=Video.ContentType.CLIP,
            url=f'https://www.youtube.com/watch?v=old-clip-{index}',
            published_date=old_date + timedelta(minutes=index),
        )
        for index in range(10)
    ])
    new_date = datetime(2026, 1, 1, tzinfo=dt_timezone.utc)
    incoming = [
        make_video(
            external_id=f'new-video-{index}',
            content_type=Video.ContentType.VIDEO,
            url=f'https://www.youtube.com/watch?v=new-video-{index}',
            published_date=new_date + timedelta(minutes=index),
        )
        for index in range(30)
    ] + [
        make_video(
            external_id=f'new-clip-{index}',
            content_type=Video.ContentType.CLIP,
            url=f'https://www.youtube.com/watch?v=new-clip-{index}',
            published_date=new_date + timedelta(minutes=index),
        )
        for index in range(50)
    ]

    result = VideoIngestionService().save(
        playlist,
        make_result(videos=incoming),
    )

    assert result.parsed_count == 80
    assert result.created_count == 80
    assert result.deleted_count == 0
    assert Video.objects.filter(playlist=playlist, content_type='video').count() == 30
    assert Video.objects.filter(playlist=playlist, content_type='clip').count() == 50
    assert Video.objects.filter(playlist=vk_playlist, content_type='video').count() == 20
    assert Video.objects.filter(playlist=vk_playlist, content_type='clip').count() == 10
