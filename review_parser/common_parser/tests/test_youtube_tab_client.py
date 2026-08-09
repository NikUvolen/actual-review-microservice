import pytest
from yt_dlp.utils import DownloadError

from common_parser.parsing.exceptions import ProviderRequestError
from common_parser.parsing.video.clients import youtube_tabs as tab_client_module
from common_parser.parsing.video.clients.youtube_tabs import YouTubeTabClient


class FakeYoutubeDL:
    payload = None
    error = None
    options = None
    requested_url = None

    def __init__(self, options):
        self.__class__.options = options

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def extract_info(self, url, download):
        self.__class__.requested_url = url
        if self.__class__.error:
            raise self.__class__.error
        return self.__class__.payload


def test_youtube_tab_client_extracts_unique_ids_with_limit(monkeypatch):
    FakeYoutubeDL.error = None
    FakeYoutubeDL.payload = {
        'entries': [
            {'id': 'video-1'},
            None,
            {'id': 'video-1'},
            {'id': 'video-2'},
            {'id': 'video-3'},
        ]
    }
    monkeypatch.setattr(tab_client_module, 'YoutubeDL', FakeYoutubeDL)

    video_ids = YouTubeTabClient().get_video_ids(
        'https://www.youtube.com/@channel/videos?feature=shared',
        tab='shorts',
        limit=2,
    )

    assert video_ids == ['video-1', 'video-2']
    assert FakeYoutubeDL.requested_url == (
        'https://www.youtube.com/@channel/shorts'
    )
    assert FakeYoutubeDL.options['playlistend'] == 2
    assert FakeYoutubeDL.options['extract_flat'] == 'in_playlist'


def test_youtube_tab_client_wraps_extractor_error(monkeypatch):
    FakeYoutubeDL.payload = None
    FakeYoutubeDL.error = DownloadError('YouTube is unavailable')
    monkeypatch.setattr(tab_client_module, 'YoutubeDL', FakeYoutubeDL)

    with pytest.raises(ProviderRequestError) as exc_info:
        YouTubeTabClient().get_video_ids(
            'https://www.youtube.com/@channel/videos',
            tab='videos',
            limit=30,
        )

    assert exc_info.value.provider == 'youtube'
    assert exc_info.value.status_code == 502
