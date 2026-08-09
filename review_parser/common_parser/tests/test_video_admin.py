import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse

from common_parser import admin as common_parser_admin
from common_parser.models import Organization, Playlist
from common_parser.parsing.video.ingestion import VideoIngestionResult


@pytest.fixture
def video_admin_context(db):
    user_model = get_user_model()
    admin_user = user_model.objects.create_superuser(
        username='video-admin',
        password='test-password',
        email='video-admin@example.com',
    )
    owner = user_model.objects.create_user(username='video-organization-owner')
    organization = Organization.objects.create(
        user=owner,
        name='Video admin organization',
        inn='1234567890',
    )
    playlist = Playlist.objects.create(
        organization=organization,
        provider='youtube',
        source_url='https://www.youtube.com/@example/videos',
    )
    return admin_user, playlist


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_admin_runs_sync_video_parsing(
    client,
    video_admin_context,
    monkeypatch,
):
    admin_user, playlist = video_admin_context
    client.force_login(admin_user)

    class FakeParsingOrchestrator:
        called_with = None

        def parse_playlist_sync(self, playlist_id):
            self.__class__.called_with = playlist_id
            return VideoIngestionResult(3, 2, 1, 4)

    monkeypatch.setattr(
        common_parser_admin,
        'ParsingOrchestrator',
        FakeParsingOrchestrator,
    )
    change_url = reverse(
        'admin:common_parser_playlist_change',
        args=[playlist.pk],
    )

    response = client.post(
        reverse(
            'admin:common_parser_playlist_parse_sync',
            args=[playlist.pk],
        )
    )

    assert response.status_code == 302
    assert response.url == change_url
    assert FakeParsingOrchestrator.called_with == playlist.pk


@pytest.mark.django_db
@override_settings(DEBUG=False)
def test_admin_blocks_sync_video_parsing_outside_debug(
    client,
    video_admin_context,
):
    admin_user, playlist = video_admin_context
    client.force_login(admin_user)

    response = client.post(
        reverse(
            'admin:common_parser_playlist_parse_sync',
            args=[playlist.pk],
        )
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_admin_runs_async_video_parsing(
    client,
    video_admin_context,
    monkeypatch,
):
    admin_user, playlist = video_admin_context
    client.force_login(admin_user)

    class FakeParsingOrchestrator:
        called_with = None

        def parse_playlist_async(self, playlist_id):
            self.__class__.called_with = playlist_id
            return 'video-task-id'

    monkeypatch.setattr(
        common_parser_admin,
        'ParsingOrchestrator',
        FakeParsingOrchestrator,
    )

    response = client.post(
        reverse(
            'admin:common_parser_playlist_parse_async',
            args=[playlist.pk],
        )
    )

    assert response.status_code == 302
    assert FakeParsingOrchestrator.called_with == playlist.pk
