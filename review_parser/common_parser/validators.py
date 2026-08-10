import re
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError


TWOGIS_DOMAINS = ('2gis.ru', '2gis.com')
TWOGIS_FIRM_PATH_PATTERN = re.compile(r'(?:^|/)firm/\d+(?:/|$)')
YOUTUBE_DOMAINS = ('youtube.com',)
YOUTUBE_CHANNEL_PATH_PATTERN = re.compile(r'^/@[^/]+/videos/?$')
VK_VIDEO_DOMAINS = ('vkvideo.ru', 'vk.com')
VK_SCREEN_NAME_PATTERN = re.compile(r'^[A-Za-z0-9_.-]+$')


def validate_twogis_source_url(source_url: str) -> None:
    parts = urlsplit(source_url)
    hostname = (parts.hostname or '').lower()

    domain_is_valid = any(
        hostname == domain or hostname.endswith(f'.{domain}')
        for domain in TWOGIS_DOMAINS
    )
    firm_path_is_valid = bool(TWOGIS_FIRM_PATH_PATTERN.search(parts.path))

    if not domain_is_valid or not firm_path_is_valid:
        raise ValidationError(
            '2GIS URL must contain a numeric firm ID: '
            'https://2gis.ru/<city>/firm/<firm_id>.'
        )


def validate_youtube_channel_url(source_url: str) -> None:
    parts = urlsplit(source_url)
    hostname = (parts.hostname or '').lower()

    domain_is_valid = any(
        hostname == domain or hostname.endswith(f'.{domain}')
        for domain in YOUTUBE_DOMAINS
    )
    path_is_valid = bool(YOUTUBE_CHANNEL_PATH_PATTERN.fullmatch(parts.path))

    if parts.scheme != 'https' or not domain_is_valid or not path_is_valid:
        raise ValidationError(
            'YouTube URL must point to a channel videos page: '
            'https://www.youtube.com/@channel/videos.'
        )


def extract_vk_video_screen_name(source_url: str) -> str:
    """Return a VK public owner screen name from a VK Video or VK URL."""
    parts = urlsplit(source_url)
    hostname = (parts.hostname or '').lower()
    domain_is_valid = any(
        hostname == domain or hostname.endswith(f'.{domain}')
        for domain in VK_VIDEO_DOMAINS
    )
    path_parts = [part for part in parts.path.split('/') if part]

    if not domain_is_valid or parts.scheme != 'https' or len(path_parts) != 1:
        raise ValidationError(
            'VK URL must point to a public owner: '
            'https://vkvideo.ru/@channel or https://vk.com/channel.'
        )

    screen_name = path_parts[0].removeprefix('@')
    if not screen_name or not VK_SCREEN_NAME_PATTERN.fullmatch(screen_name):
        raise ValidationError(
            'VK URL must contain a valid public owner screen name.'
        )
    if hostname.endswith('vkvideo.ru') and not path_parts[0].startswith('@'):
        raise ValidationError(
            'VK Video URL must point to a public owner: '
            'https://vkvideo.ru/@channel.'
        )
    return screen_name


def validate_vk_video_source_url(source_url: str) -> None:
    extract_vk_video_screen_name(source_url)
