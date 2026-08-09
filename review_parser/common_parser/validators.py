import re
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError


TWOGIS_DOMAINS = ('2gis.ru', '2gis.com')
TWOGIS_FIRM_PATH_PATTERN = re.compile(r'(?:^|/)firm/\d+(?:/|$)')
YOUTUBE_DOMAINS = ('youtube.com',)
YOUTUBE_CHANNEL_PATH_PATTERN = re.compile(r'^/@[^/]+/videos/?$')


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
