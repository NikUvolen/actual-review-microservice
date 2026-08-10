from typing import Any

from common_parser.parsing.exceptions import (
    InvalidSourceUrlError,
    ParserError,
    ProviderRequestError,
)
from common_parser.services.http_client import get as http_get


class VKVideoClient:
    """Thin client for the VK API methods used by the video parser."""

    base_url = 'https://api.vk.com/method'
    api_version = '5.131'
    max_videos_per_request = 200

    def __init__(self, access_token: str):
        if not access_token:
            raise ParserError('VK_API_ACCESS_TOKEN is not configured.')
        self.access_token = access_token

    def _call(self, method: str, **params: Any) -> dict[str, Any]:
        response = http_get(
            f'{self.base_url}/{method}',
            params={
                **params,
                'access_token': self.access_token,
                'v': self.api_version,
            },
        )
        if response.status_code != 200:
            raise ProviderRequestError(
                provider='vk',
                status_code=response.status_code,
                response_text=response.text,
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise ParserError('VK returned invalid JSON.') from exc

        if error := payload.get('error'):
            raise ProviderRequestError(
                provider='vk',
                status_code=400,
                response_text=(
                    f"VK API error {error.get('error_code')}: "
                    f"{error.get('error_msg')}"
                ),
            )
        result = payload.get('response')
        if not isinstance(result, dict):
            raise ParserError('VK returned an invalid response payload.')
        return result

    def resolve_owner_id(self, screen_name: str) -> int:
        result = self._call(
            'utils.resolveScreenName',
            screen_name=screen_name,
        )
        if not result:
            raise InvalidSourceUrlError(
                f'VK public owner was not found: {screen_name}'
            )

        object_type = result.get('type')
        object_id = result.get('object_id')
        if not isinstance(object_id, int):
            raise ParserError('VK did not return a valid owner ID.')
        if object_type in {'group', 'page'}:
            return -object_id
        if object_type == 'user':
            return object_id
        raise InvalidSourceUrlError(
            'VK URL must belong to a user, group, or public page.'
        )

    def get_videos(self, owner_id: int, limit: int) -> list[dict[str, Any]]:
        result = self._call(
            'video.get',
            owner_id=owner_id,
            count=min(limit, self.max_videos_per_request),
            extended=1,
        )
        items = result.get('items') or []
        return [item for item in items if isinstance(item, dict)]
