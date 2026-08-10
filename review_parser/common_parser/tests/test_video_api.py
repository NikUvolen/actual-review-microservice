from datetime import datetime, timezone as dt_timezone

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from common_parser.models import Organization, Playlist, Video


@pytest.fixture
def video_api_context():
    user_model = get_user_model()
    owner = user_model.objects.create_user(username='video-owner')
    other_owner = user_model.objects.create_user(username='other-video-owner')
    organization = Organization.objects.create(
        user=owner,
        name='Video organization',
        inn='1234567890',
    )
    other_organization = Organization.objects.create(
        user=other_owner,
        name='Other video organization',
        inn='0987654321',
    )
    client = APIClient()
    client.force_authenticate(user=owner)
    return client, organization, other_organization


def create_playlist(organization, handle='example') -> Playlist:
    return Playlist.objects.create(
        organization=organization,
        provider='youtube',
        source_url=f'https://www.youtube.com/@{handle}/videos',
    )


def create_video(playlist, external_id, **overrides) -> Video:
    values = {
        'url': f'https://www.youtube.com/watch?v={external_id}',
        'title': external_id,
        'published_date': datetime(2026, 8, 1, tzinfo=dt_timezone.utc),
        'view_count': 100,
        'like_count': 10,
    }
    values.update(overrides)
    return Video.objects.create(
        playlist=playlist,
        external_id=external_id,
        **values,
    )


@pytest.mark.django_db
def test_playlist_create_starts_initial_parsing_for_own_organization(
    monkeypatch,
    video_api_context,
):
    client, organization, _ = video_api_context
    called_ids = []

    class FakeParsingOrchestrator:
        def parse_playlist_async(self, playlist_id):
            called_ids.append(playlist_id)
            return 'youtube-task-id'

    monkeypatch.setattr(
        'common_parser.views.videos.ParsingOrchestrator',
        FakeParsingOrchestrator,
    )

    response = client.post(
        reverse('playlist-list'),
        {
            'provider': 'youtube',
            'source_url': 'https://www.youtube.com/@example/videos',
        },
        format='json',
    )

    playlist = Playlist.objects.get(organization=organization)
    assert response.status_code == 201
    assert called_ids == [playlist.pk]
    assert response.data['task_id'] == 'youtube-task-id'
    assert response.data['status'] == 'PENDING'
    assert response.data['playlist']['organization'] == organization.pk


@pytest.mark.django_db
@pytest.mark.parametrize(
    ('payload', 'field'),
    [
        ({'provider': 'vk', 'source_url': 'https://vkvideo.ru/video-1_2'}, 'source_url'),
        ({'provider': 'youtube', 'source_url': 'https://youtube.com/watch?v=1'}, 'source_url'),
    ],
)
def test_playlist_create_rejects_unsupported_or_invalid_source(
    video_api_context,
    payload,
    field,
):
    client, _, _ = video_api_context

    response = client.post(reverse('playlist-list'), payload, format='json')

    assert response.status_code == 400
    assert field in response.data


@pytest.mark.django_db
def test_playlist_create_accepts_vk_public_owner_url(
    monkeypatch,
    video_api_context,
):
    client, organization, _ = video_api_context

    class FakeParsingOrchestrator:
        def parse_playlist_async(self, playlist_id):
            return f'vk-task-{playlist_id}'

    monkeypatch.setattr(
        'common_parser.views.videos.ParsingOrchestrator',
        FakeParsingOrchestrator,
    )

    response = client.post(
        reverse('playlist-list'),
        {
            'provider': 'vk',
            'source_url': 'https://vkvideo.ru/@natalnaya_karta_show',
        },
        format='json',
    )

    playlist = Playlist.objects.get(organization=organization, provider='vk')
    assert response.status_code == 201
    assert response.data['playlist']['id'] == playlist.pk
    assert response.data['task_id'] == f'vk-task-{playlist.pk}'


@pytest.mark.django_db
def test_video_list_returns_only_own_organization_videos(video_api_context):
    client, organization, other_organization = video_api_context
    own_playlist = create_playlist(organization)
    foreign_playlist = create_playlist(other_organization, 'foreign')
    own_video = create_video(own_playlist, 'own-video')
    create_video(foreign_playlist, 'foreign-video')

    response = client.get(reverse('video-list'))

    assert response.status_code == 200
    assert response.data['count'] == 1
    assert response.data['results'][0]['id'] == own_video.pk
    assert response.data['results'][0]['provider'] == 'youtube'


@pytest.mark.django_db
def test_video_list_applies_filters_ordering_and_pagination(video_api_context):
    client, organization, _ = video_api_context
    playlist = create_playlist(organization)
    create_video(
        playlist,
        'older',
        published_date=datetime(2026, 7, 1, tzinfo=dt_timezone.utc),
        view_count=50,
    )
    newest = create_video(
        playlist,
        'newest',
        published_date=datetime(2026, 8, 2, tzinfo=dt_timezone.utc),
        view_count=500,
    )

    response = client.get(
        reverse('video-list'),
        {
            'provider': 'youtube',
            'date_from': '2026-08-01',
            'ordering': '-view_count',
            'page_size': 1,
        },
    )

    assert response.status_code == 200
    assert response.data['count'] == 1
    assert response.data['results'][0]['id'] == newest.pk


@pytest.mark.django_db
def test_video_list_filters_by_content_type(video_api_context):
    client, organization, _ = video_api_context
    playlist = create_playlist(organization)
    create_video(playlist, 'regular-video', content_type='video')
    clip = create_video(playlist, 'short-video', content_type='clip')

    response = client.get(
        reverse('video-list'),
        {'content_type': 'clip'},
    )

    assert response.status_code == 200
    assert response.data['count'] == 1
    assert response.data['results'][0]['id'] == clip.pk
    assert response.data['results'][0]['content_type'] == 'clip'


@pytest.mark.django_db
def test_video_list_rejects_page_size_over_limit(video_api_context):
    client, _, _ = video_api_context

    response = client.get(reverse('video-list'), {'page_size': 51})

    assert response.status_code == 400
    assert 'page_size' in response.data


@pytest.mark.django_db
def test_playlist_video_list_hides_foreign_playlist(video_api_context):
    client, _, other_organization = video_api_context
    foreign_playlist = create_playlist(other_organization, 'foreign')

    response = client.get(
        reverse(
            'playlist-video-list',
            kwargs={'playlist_id': foreign_playlist.pk},
        )
    )

    assert response.status_code == 404
