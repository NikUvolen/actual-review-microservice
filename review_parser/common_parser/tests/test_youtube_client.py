import pytest

from common_parser.parsing.exceptions import (
    InvalidSourceUrlError,
    ParserError,
    ProviderRequestError,
)
from common_parser.parsing.video.clients import youtube as youtube_client_module
from common_parser.parsing.video.clients.youtube import YouTubeClient


class FakeResponse:
    def __init__(self, payload=None, status_code=200, text=''):
        self.payload = payload
        self.status_code = status_code
        self.text = text

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def test_youtube_client_requires_api_key():
    with pytest.raises(ParserError, match='YOUTUBE_API_KEY'):
        YouTubeClient('')


def test_youtube_client_gets_channel_by_handle(monkeypatch):
    captured: dict = {}

    def fake_get(url, **kwargs):
        captured['url'] = url
        captured['params'] = kwargs['params']
        return FakeResponse({'items': [{'id': 'channel-1'}]})

    monkeypatch.setattr(youtube_client_module, 'http_get', fake_get)

    channel = YouTubeClient('api-key').get_channel('@channel')

    assert channel == {'id': 'channel-1'}
    assert captured['url'].endswith('/channels')
    assert captured['params'] == {
        'part': 'snippet,contentDetails',
        'forHandle': '@channel',
        'maxResults': 1,
        'key': 'api-key',
    }


def test_youtube_client_raises_when_channel_does_not_exist(monkeypatch):
    monkeypatch.setattr(
        youtube_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse({'items': []}),
    )

    with pytest.raises(InvalidSourceUrlError, match='was not found'):
        YouTubeClient('api-key').get_channel('@missing')


def test_youtube_client_gets_at_most_fifty_upload_ids(monkeypatch):
    captured_params: dict = {}

    def fake_get(url, **kwargs):
        captured_params.update(kwargs['params'])
        return FakeResponse({
            'items': [
                {'contentDetails': {'videoId': 'video-1'}},
                {'contentDetails': {}},
                {'contentDetails': {'videoId': 'video-2'}},
            ]
        })

    monkeypatch.setattr(youtube_client_module, 'http_get', fake_get)

    video_ids = YouTubeClient('api-key').get_upload_video_ids(
        'uploads-1',
        limit=100,
    )

    assert video_ids == ['video-1', 'video-2']
    assert captured_params['playlistId'] == 'uploads-1'
    assert captured_params['maxResults'] == 50


def test_youtube_client_preserves_upload_order_and_omits_unavailable_videos(
    monkeypatch,
):
    def fake_get(url, **kwargs):
        assert kwargs['params']['id'] == 'video-2,video-private,video-1'
        return FakeResponse({
            'items': [
                {'id': 'video-1'},
                {'id': 'video-2'},
            ]
        })

    monkeypatch.setattr(youtube_client_module, 'http_get', fake_get)

    videos = YouTubeClient('api-key').get_videos(
        ['video-2', 'video-private', 'video-1']
    )

    assert [video['id'] for video in videos] == ['video-2', 'video-1']


def test_youtube_client_loads_video_metadata_in_batches_of_fifty(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        ids = kwargs['params']['id'].split(',')
        calls.append(ids)
        return FakeResponse({'items': [{'id': video_id} for video_id in ids]})

    monkeypatch.setattr(youtube_client_module, 'http_get', fake_get)
    video_ids = [f'video-{index}' for index in range(80)]

    videos = YouTubeClient('api-key').get_videos(video_ids)

    assert len(calls) == 2
    assert len(calls[0]) == 50
    assert len(calls[1]) == 30
    assert [video['id'] for video in videos] == video_ids


def test_youtube_client_raises_provider_error_for_http_failure(monkeypatch):
    monkeypatch.setattr(
        youtube_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse(
            status_code=503,
            text='Service unavailable',
        ),
    )

    with pytest.raises(ProviderRequestError) as exc_info:
        YouTubeClient('api-key').get_channel('@channel')

    assert exc_info.value.provider == 'youtube'
    assert exc_info.value.status_code == 503


def test_youtube_client_raises_parser_error_for_invalid_json(monkeypatch):
    monkeypatch.setattr(
        youtube_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse(ValueError('invalid json')),
    )

    with pytest.raises(ParserError, match='invalid JSON'):
        YouTubeClient('api-key').get_channel('@channel')
