import pytest
from django.contrib.auth import get_user_model

from common_parser import tasks
from common_parser.models import Organization, Playlist
from common_parser.parsing.exceptions import InvalidSourceUrlError, ProviderRequestError
from common_parser.parsing.video.ingestion import VideoIngestionResult
from review_parser.celery import app as celery_app


@pytest.fixture
def playlist() -> Playlist:
    user = get_user_model().objects.create_user(username='video-task-user')
    organization = Organization.objects.create(
        user=user,
        name='Video task organization',
        inn='1234567890',
    )
    return Playlist.objects.create(
        organization=organization,
        provider='youtube',
        source_url='https://www.youtube.com/@example/videos',
    )


@pytest.mark.django_db
def test_parse_playlist_videos_async_returns_counts(monkeypatch, playlist):
    class FakeVideoParsingService:
        called_with = None

        def parse_and_save_playlist(self, parsed_playlist):
            self.__class__.called_with = parsed_playlist
            return VideoIngestionResult(
                parsed_count=3,
                created_count=2,
                updated_count=1,
                deleted_count=4,
            )

    monkeypatch.setattr(tasks, 'VideoParsingService', FakeVideoParsingService)

    result = tasks.parse_playlist_videos_async(playlist.pk)

    assert FakeVideoParsingService.called_with == playlist
    assert result['playlist_id'] == playlist.pk
    assert result['provider'] == 'youtube'
    assert result['parsed'] == 3
    assert result['created'] == 2
    assert result['updated'] == 1
    assert result['deleted'] == 4
    assert isinstance(result['duration_ms'], int)


@pytest.mark.django_db
def test_parse_playlist_videos_async_retries_temporary_error(monkeypatch, playlist):
    class RetryCalled(Exception):
        def __init__(self, exc):
            self.exc = exc

    class FakeVideoParsingService:
        def parse_and_save_playlist(self, parsed_playlist):
            raise ProviderRequestError('youtube', 503, 'Service unavailable')

    def fake_retry(*, exc):
        raise RetryCalled(exc)

    monkeypatch.setattr(tasks, 'VideoParsingService', FakeVideoParsingService)
    monkeypatch.setattr(tasks.parse_playlist_videos_async, 'retry', fake_retry)

    with pytest.raises(RetryCalled) as exc_info:
        tasks.parse_playlist_videos_async(playlist.pk)

    assert isinstance(exc_info.value.exc, ProviderRequestError)


@pytest.mark.django_db
def test_parse_playlist_videos_async_does_not_retry_permanent_error(
    monkeypatch,
    playlist,
):
    class RetryCalled(Exception):
        pass

    class FakeVideoParsingService:
        def parse_and_save_playlist(self, parsed_playlist):
            raise InvalidSourceUrlError('Invalid YouTube URL')

    def fake_retry(*, exc):
        raise RetryCalled

    monkeypatch.setattr(tasks, 'VideoParsingService', FakeVideoParsingService)
    monkeypatch.setattr(tasks.parse_playlist_videos_async, 'retry', fake_retry)

    with pytest.raises(InvalidSourceUrlError):
        tasks.parse_playlist_videos_async(playlist.pk)


def test_enqueue_scheduled_playlist_parsing_returns_task_ids(monkeypatch):
    class FakeParsingOrchestrator:
        def parse_all_playlists_async(self):
            return ['video-task-1', 'video-task-2']

    monkeypatch.setattr(tasks, 'ParsingOrchestrator', FakeParsingOrchestrator)

    result = tasks.enqueue_scheduled_playlist_parsing()

    assert result == {
        'enqueued_count': 2,
        'task_ids': ['video-task-1', 'video-task-2'],
    }


def test_celery_beat_runs_video_parsing_on_friday_at_six():
    beat_entry = celery_app.conf.beat_schedule[
        'enqueue-scheduled-playlist-parsing'
    ]
    schedule = beat_entry['schedule']

    assert beat_entry['task'] == 'enqueue_scheduled_playlist_parsing'
    assert schedule.minute == {0}
    assert schedule.hour == {6}
    assert schedule.day_of_week == {5}
