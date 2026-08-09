from datetime import datetime, timezone

import pytest

from common_parser.parsing.exceptions import InvalidSourceUrlError
from common_parser.parsing.video.providers.youtube import YouTubeParser


def make_raw_video(video_id: str, **overrides) -> dict:
    raw_video = {
        'id': video_id,
        'snippet': {
            'title': f'Title {video_id}',
            'description': f'Description {video_id}',
            'channelTitle': 'Test channel',
            'publishedAt': '2026-08-01T10:20:30Z',
            'liveBroadcastContent': 'none',
            'thumbnails': {
                'medium': {'url': 'https://example.com/medium.jpg'},
                'maxres': {'url': 'https://example.com/maxres.jpg'},
            },
        },
        'contentDetails': {'duration': 'PT1H2M3S'},
        'statistics': {
            'viewCount': '1000',
            'likeCount': '100',
            'commentCount': '10',
        },
    }
    raw_video.update(overrides)
    return raw_video


class FakeYouTubeClient:
    requested_handle: str | None = None

    def __init__(self, raw_videos=None, channel=None):
        self.raw_videos = raw_videos or [make_raw_video('video-1')]
        self.channel = channel or {
            'snippet': {'title': 'Test channel'},
            'contentDetails': {
                'relatedPlaylists': {'uploads': 'uploads-1'},
            },
        }

    def get_channel(self, handle: str) -> dict:
        self.requested_handle = handle
        return self.channel

    def get_videos(self, video_ids: list[str]) -> list[dict]:
        videos_by_id = {video['id']: video for video in self.raw_videos}
        return [videos_by_id[video_id] for video_id in video_ids]


class FakeYouTubeTabClient:
    def __init__(self, video_ids=None, clip_ids=None):
        self.video_ids = video_ids or []
        self.clip_ids = clip_ids or []
        self.calls = []

    def get_video_ids(self, source_url, tab, limit):
        self.calls.append((source_url, tab, limit))
        ids = self.video_ids if tab == 'videos' else self.clip_ids
        return ids[:limit]


def test_youtube_parser_normalizes_video_and_decodes_channel_handle():
    client = FakeYouTubeClient()
    tab_client = FakeYouTubeTabClient(video_ids=['video-1'])
    parser = YouTubeParser(client=client, tab_client=tab_client)
    source_url = (
        'https://www.youtube.com/'
        '@%D0%96%D0%BC%D0%B8%D0%BB%D1%8C/videos'
    )

    result = parser.parse(source_url)

    assert client.requested_handle == '@Жмиль'
    assert tab_client.calls == [
        (source_url, 'shorts', 50),
        (source_url, 'videos', 80),
    ]
    assert result.provider == 'youtube'
    assert result.source_url == source_url
    assert result.source_title == 'Test channel'
    assert result.external_playlist_id == 'uploads-1'
    assert len(result.videos) == 1

    video = result.videos[0]
    assert video.external_id == 'video-1'
    assert video.content_type == 'video'
    assert video.url == 'https://www.youtube.com/watch?v=video-1'
    assert video.title == 'Title video-1'
    assert video.description == 'Description video-1'
    assert video.author == 'Test channel'
    assert video.duration_seconds == 3723
    assert video.preview_url == 'https://example.com/maxres.jpg'
    assert video.published_date == datetime(
        2026, 8, 1, 10, 20, 30, tzinfo=timezone.utc
    )
    assert video.view_count == 1000
    assert video.like_count == 100
    assert video.comment_count == 10


def test_youtube_parser_skips_live_and_upcoming_broadcasts():
    normal = make_raw_video('normal')
    live = make_raw_video('live')
    live['snippet']['liveBroadcastContent'] = 'live'
    upcoming = make_raw_video('upcoming')
    upcoming['snippet']['liveBroadcastContent'] = 'upcoming'

    result = YouTubeParser(
        client=FakeYouTubeClient([normal, live, upcoming]),
        tab_client=FakeYouTubeTabClient(
            video_ids=['normal', 'live', 'upcoming'],
        ),
    ).parse('https://www.youtube.com/@channel/videos')

    assert [video.external_id for video in result.videos] == ['normal']


def test_youtube_parser_returns_at_most_thirty_regular_videos():
    raw_videos = [make_raw_video(f'video-{index}') for index in range(60)]

    result = YouTubeParser(
        client=FakeYouTubeClient(raw_videos),
        tab_client=FakeYouTubeTabClient(
            video_ids=[video['id'] for video in raw_videos],
        ),
    ).parse('https://www.youtube.com/@channel/videos')

    assert len(result.videos) == 30
    assert result.videos[-1].external_id == 'video-29'


def test_youtube_parser_separates_clips_and_prioritizes_short_tab():
    raw_videos = [
        make_raw_video('regular-1'),
        make_raw_video('overlap'),
        make_raw_video('clip-1'),
    ]
    parser = YouTubeParser(
        client=FakeYouTubeClient(raw_videos),
        tab_client=FakeYouTubeTabClient(
            video_ids=['regular-1', 'overlap'],
            clip_ids=['overlap', 'clip-1'],
        ),
    )

    result = parser.parse('https://www.youtube.com/@channel/videos')

    assert [video.external_id for video in result.videos] == [
        'regular-1',
        'overlap',
        'clip-1',
    ]
    assert [video.content_type for video in result.videos] == [
        'video',
        'clip',
        'clip',
    ]


def test_youtube_parser_uses_none_for_missing_optional_values():
    raw_video = {
        'id': 'video-1',
        'snippet': {
            'title': 'Minimal video',
            'liveBroadcastContent': 'none',
        },
        'contentDetails': {'duration': 'invalid'},
        'statistics': {},
    }

    result = YouTubeParser(
        client=FakeYouTubeClient([raw_video]),
        tab_client=FakeYouTubeTabClient(video_ids=['video-1']),
    ).parse('https://www.youtube.com/@channel/videos')

    video = result.videos[0]
    assert video.description == ''
    assert video.author is None
    assert video.duration_seconds is None
    assert video.preview_url is None
    assert video.published_date is None
    assert video.view_count is None
    assert video.like_count is None
    assert video.comment_count is None


@pytest.mark.parametrize(
    'source_url',
    [
        'https://www.youtube.com/watch?v=video-1',
        'https://www.youtube.com/@channel',
        'https://example.com/@channel/videos',
        'http://www.youtube.com/@channel/videos',
    ],
)
def test_youtube_parser_rejects_invalid_channel_url(source_url):
    with pytest.raises(InvalidSourceUrlError):
        YouTubeParser(
            client=FakeYouTubeClient(),
            tab_client=FakeYouTubeTabClient(),
        ).parse(source_url)


def test_youtube_parser_raises_when_uploads_playlist_is_missing():
    client = FakeYouTubeClient(channel={
        'snippet': {'title': 'Test channel'},
        'contentDetails': {'relatedPlaylists': {}},
    })

    with pytest.raises(InvalidSourceUrlError, match='uploads playlist'):
        YouTubeParser(
            client=client,
            tab_client=FakeYouTubeTabClient(),
        ).parse(
            'https://www.youtube.com/@channel/videos'
        )
