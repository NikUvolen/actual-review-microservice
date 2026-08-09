from typing import Any

from common_parser.parsing.exceptions import (
    InvalidSourceUrlError,
    ParserError,
    ProviderRequestError,
)
from common_parser.services.http_client import get as http_get


class YouTubeClient:
    base_url = 'https://www.googleapis.com/youtube/v3'

    def __init__(self, api_key: str):
        if not api_key:
            raise ParserError('YOUTUBE_API_KEY is not configured.')
        self.api_key = api_key

    def _get(self, resource: str, **params: Any) -> dict[str, Any]:
        response = http_get(
            f'{self.base_url}/{resource}',
            params={**params, 'key': self.api_key},
        )
        if response.status_code != 200:
            raise ProviderRequestError(
                provider='youtube',
                status_code=response.status_code,
                response_text=response.text,
            )

        try:
            return response.json()
        except ValueError as exc:
            raise ParserError('YouTube returned invalid JSON.') from exc

    def get_channel(self, handle: str) -> dict[str, Any]:
        payload = self._get(
            'channels',
            part='snippet,contentDetails',
            forHandle=handle,
            maxResults=1,
        )
        items = payload.get('items') or []
        if not items:
            raise InvalidSourceUrlError(
                f'YouTube channel was not found for handle: {handle}'
            )
        return items[0]

    def get_upload_video_ids(
        self,
        uploads_playlist_id: str,
        limit: int = 50,
    ) -> list[str]:
        payload = self._get(
            'playlistItems',
            part='contentDetails',
            playlistId=uploads_playlist_id,
            maxResults=min(limit, 50),
        )
        return [
            item['contentDetails']['videoId']
            for item in payload.get('items') or []
            if item.get('contentDetails', {}).get('videoId')
        ]

    def get_videos(self, video_ids: list[str]) -> list[dict[str, Any]]:
        if not video_ids:
            return []

        videos_by_id: dict[str, dict[str, Any]] = {}
        for offset in range(0, len(video_ids), 50):
            batch = video_ids[offset:offset + 50]
            payload = self._get(
                'videos',
                part='snippet,contentDetails,statistics,status',
                id=','.join(batch),
                maxResults=len(batch),
            )
            videos_by_id.update({
                item['id']: item
                for item in payload.get('items') or []
                if item.get('id')
            })
        return [videos_by_id[video_id] for video_id in video_ids if video_id in videos_by_id]
