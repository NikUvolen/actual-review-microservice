from typing import Any, Literal
from urllib.parse import urlsplit, urlunsplit

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from common_parser.parsing.exceptions import ProviderRequestError


class YouTubeTabClient:
    """Extract video IDs from public YouTube channel tabs."""

    ydl_options: dict[str, Any] = {
        'extract_flat': 'in_playlist',
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'socket_timeout': 15,
        'retries': 2,
        'extractor_retries': 2,
    }

    def get_video_ids(
        self,
        source_url: str,
        tab: Literal['videos', 'shorts'],
        limit: int,
    ) -> list[str]:
        parts = urlsplit(source_url)
        channel_path = parts.path.rstrip('/').removesuffix('/videos')
        channel_url = urlunsplit((
            parts.scheme,
            parts.netloc,
            channel_path,
            '',
            '',
        ))
        tab_url = f'{channel_url}/{tab}'
        options = {
            **self.ydl_options,
            'playlistend': limit,
        }

        try:
            with YoutubeDL(options) as ydl:
                payload = ydl.extract_info(tab_url, download=False)
        except DownloadError as exc:
            raise ProviderRequestError(
                provider='youtube',
                status_code=502,
                response_text=str(exc),
            ) from exc

        if not payload:
            return []

        video_ids: list[str] = []
        seen: set[str] = set()
        for entry in payload.get('entries') or []:
            if not entry:
                continue
            video_id = entry.get('id')
            if not video_id or video_id in seen:
                continue
            seen.add(video_id)
            video_ids.append(str(video_id))
            if len(video_ids) == limit:
                break
        return video_ids
