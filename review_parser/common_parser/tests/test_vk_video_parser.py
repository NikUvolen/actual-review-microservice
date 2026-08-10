from datetime import datetime, timezone

import pytest

from common_parser.parsing.exceptions import InvalidSourceUrlError
from common_parser.parsing.video.providers.vk import VKVideoParser


def make_raw_video(video_id: int, **overrides) -> dict:
    video = {
        'id': video_id,
        'title': f'Video {video_id}',
        'description': f'Description {video_id}',
        'duration': 75,
        'date': 1_754_005_230,
        'views': 1000,
        'likes': {'count': 100},
        'comments': 10,
        'player': f'https://vkvideo.ru/video_ext.php?id={video_id}',
        'image': [
            {'url': f'https://example.com/{video_id}-small.jpg', 'width': 320},
            {'url': f'https://example.com/{video_id}-large.jpg', 'width': 800},
        ],
    }
    video.update(overrides)
    return video


class FakeVKVideoClient:
    def __init__(self, videos=None):
        self.videos = videos or [make_raw_video(1)]
        self.requested_screen_name = None
        self.requested_owner_id = None
        self.requested_limit = None

    def resolve_owner_id(self, screen_name):
        self.requested_screen_name = screen_name
        return -211232966

    def get_videos(self, owner_id, limit):
        self.requested_owner_id = owner_id
        self.requested_limit = limit
        return self.videos[:limit]


def test_vk_parser_normalizes_video_metadata():
    client = FakeVKVideoClient()
    source_url = 'https://vkvideo.ru/@natalnaya_karta_show'

    result = VKVideoParser(client=client).parse(source_url)

    assert client.requested_screen_name == 'natalnaya_karta_show'
    assert client.requested_owner_id == -211232966
    assert client.requested_limit == 80
    assert result.provider == 'vk'
    assert result.source_url == source_url
    assert result.source_title == 'natalnaya_karta_show'
    assert result.external_playlist_id == '-211232966'

    video = result.videos[0]
    assert video.external_id == '1'
    assert video.content_type == 'video'
    assert video.url == 'https://vkvideo.ru/video_ext.php?id=1'
    assert video.title == 'Video 1'
    assert video.description == 'Description 1'
    assert video.author == 'natalnaya_karta_show'
    assert video.duration_seconds == 75
    assert video.preview_url == 'https://example.com/1-large.jpg'
    assert video.published_date == datetime(
        2025, 7, 31, 23, 40, 30, tzinfo=timezone.utc
    )
    assert video.view_count == 1000
    assert video.like_count == 100
    assert video.comment_count == 10


def test_vk_parser_uses_is_short_only_when_vk_returns_it():
    client = FakeVKVideoClient([
        make_raw_video(1, is_short=1),
        make_raw_video(2, duration=30),
    ])

    result = VKVideoParser(client=client).parse('https://vk.com/natalnaya_karta_show')

    assert [video.content_type for video in result.videos] == ['clip', 'video']


def test_vk_parser_applies_separate_video_and_clip_limits():
    raw_videos = [
        *[make_raw_video(index) for index in range(35)],
        *[make_raw_video(100 + index, is_short=1) for index in range(55)],
    ]

    result = VKVideoParser(client=FakeVKVideoClient(raw_videos)).parse(
        'https://vkvideo.ru/@channel'
    )

    assert sum(video.content_type == 'video' for video in result.videos) == 30
    assert sum(video.content_type == 'clip' for video in result.videos) == 45


def test_vk_parser_handles_missing_optional_video_fields():
    raw_video = {'id': 1, 'title': 'Minimal'}

    result = VKVideoParser(client=FakeVKVideoClient([raw_video])).parse(
        'https://vkvideo.ru/@channel'
    )

    video = result.videos[0]
    assert video.url == 'https://vk.com/video-211232966_1'
    assert video.description == ''
    assert video.duration_seconds is None
    assert video.preview_url is None
    assert video.published_date is None
    assert video.view_count is None
    assert video.like_count is None
    assert video.comment_count is None


@pytest.mark.parametrize(
    'source_url',
    [
        'https://vkvideo.ru/channel',
        'https://vkvideo.ru/video-1_2',
        'http://vkvideo.ru/@channel',
        'https://example.com/@channel',
        'https://vk.com/channel/videos',
    ],
)
def test_vk_parser_rejects_invalid_source_url(source_url):
    with pytest.raises(InvalidSourceUrlError):
        VKVideoParser(client=FakeVKVideoClient()).parse(source_url)
