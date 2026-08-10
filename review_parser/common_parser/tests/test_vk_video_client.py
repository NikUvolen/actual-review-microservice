import pytest

from common_parser.parsing.exceptions import (
    InvalidSourceUrlError,
    ParserError,
    ProviderRequestError,
)
from common_parser.parsing.video.clients import vk as vk_client_module
from common_parser.parsing.video.clients.vk import VKVideoClient


class FakeResponse:
    def __init__(self, payload=None, status_code=200, text=''):
        self.payload = payload
        self.status_code = status_code
        self.text = text

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def test_vk_client_requires_access_token():
    with pytest.raises(ParserError, match='VK_API_ACCESS_TOKEN'):
        VKVideoClient('')


def test_vk_client_resolves_group_owner_to_negative_id(monkeypatch):
    captured: dict = {}

    def fake_get(url, **kwargs):
        captured['url'] = url
        captured['params'] = kwargs['params']
        return FakeResponse({
            'response': {
                'type': 'group',
                'object_id': 211232966,
            }
        })

    monkeypatch.setattr(vk_client_module, 'http_get', fake_get)

    owner_id = VKVideoClient('token').resolve_owner_id('natalnaya_karta_show')

    assert owner_id == -211232966
    assert captured['url'].endswith('/utils.resolveScreenName')
    assert captured['params'] == {
        'screen_name': 'natalnaya_karta_show',
        'access_token': 'token',
        'v': '5.131',
    }


def test_vk_client_resolves_user_owner_to_positive_id(monkeypatch):
    monkeypatch.setattr(
        vk_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse({
            'response': {'type': 'user', 'object_id': 42}
        }),
    )

    assert VKVideoClient('token').resolve_owner_id('user') == 42


def test_vk_client_rejects_missing_or_unsupported_owner(monkeypatch):
    client = VKVideoClient('token')
    monkeypatch.setattr(
        vk_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse({'response': {}}),
    )
    with pytest.raises(InvalidSourceUrlError, match='not found'):
        client.resolve_owner_id('missing')

    monkeypatch.setattr(
        vk_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse({
            'response': {'type': 'event', 'object_id': 1}
        }),
    )
    with pytest.raises(InvalidSourceUrlError, match='user, group, or public'):
        client.resolve_owner_id('event')


def test_vk_client_gets_videos_and_limits_request_count(monkeypatch):
    captured: dict = {}

    def fake_get(url, **kwargs):
        captured['url'] = url
        captured['params'] = kwargs['params']
        return FakeResponse({
            'response': {'items': [{'id': 1}, None, {'id': 2}]}
        })

    monkeypatch.setattr(vk_client_module, 'http_get', fake_get)

    videos = VKVideoClient('token').get_videos(-123, limit=500)

    assert videos == [{'id': 1}, {'id': 2}]
    assert captured['url'].endswith('/video.get')
    assert captured['params']['owner_id'] == -123
    assert captured['params']['count'] == 200
    assert captured['params']['extended'] == 1


def test_vk_client_raises_for_http_and_vk_api_errors(monkeypatch):
    client = VKVideoClient('token')
    monkeypatch.setattr(
        vk_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse(status_code=503, text='Unavailable'),
    )
    with pytest.raises(ProviderRequestError) as http_error:
        client.get_videos(1, limit=1)
    assert http_error.value.status_code == 503

    monkeypatch.setattr(
        vk_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse({
            'error': {'error_code': 5, 'error_msg': 'Authorization failed'}
        }),
    )
    with pytest.raises(ProviderRequestError, match='Authorization failed'):
        client.get_videos(1, limit=1)


def test_vk_client_rejects_invalid_json(monkeypatch):
    monkeypatch.setattr(
        vk_client_module,
        'http_get',
        lambda *args, **kwargs: FakeResponse(ValueError('invalid json')),
    )

    with pytest.raises(ParserError, match='invalid JSON'):
        VKVideoClient('token').get_videos(1, limit=1)
