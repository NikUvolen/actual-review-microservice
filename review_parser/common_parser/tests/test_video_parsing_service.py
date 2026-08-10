from types import SimpleNamespace

import pytest

from common_parser.services.video_parsing import (
    MissingVideoSourceUrlError,
    UnknownVideoProviderError,
    VideoParsingService,
)


class FakeIngestionService:
    def __init__(self):
        self.playlist = None
        self.result = None

    def save(self, playlist, result):
        self.playlist = playlist
        self.result = result
        return 'ingestion-result'


def test_video_parsing_service_parses_and_passes_result_to_ingestion(monkeypatch):
    parse_result = object()
    parser = SimpleNamespace(parse=lambda source_url: parse_result)
    ingestion = FakeIngestionService()
    service = VideoParsingService(ingestion_service=ingestion)
    playlist = SimpleNamespace(
        pk=1,
        provider='youtube',
        source_url='https://www.youtube.com/@example/videos',
    )
    monkeypatch.setattr(service, 'get_parser', lambda provider: parser)

    result = service.parse_and_save_playlist(playlist)

    assert result == 'ingestion-result'
    assert ingestion.playlist is playlist
    assert ingestion.result is parse_result


def test_video_parsing_service_rejects_unknown_provider():
    with pytest.raises(UnknownVideoProviderError, match='unknown'):
        VideoParsingService().get_parser('unknown')


def test_video_parsing_service_rejects_missing_source_url():
    playlist = SimpleNamespace(pk=42, provider='youtube', source_url='')

    with pytest.raises(MissingVideoSourceUrlError, match='42'):
        VideoParsingService().parse_and_save_playlist(playlist)
