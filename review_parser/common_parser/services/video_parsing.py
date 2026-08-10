from common_parser.models import Playlist
from common_parser.parsing.video.ingestion import (
    VideoIngestionResult,
    VideoIngestionService,
)
from common_parser.parsing.video.providers import (
    BaseVideoParser,
    VKVideoParser,
    YouTubeParser,
)


class UnknownVideoProviderError(Exception):
    pass


class MissingVideoSourceUrlError(Exception):
    pass


class VideoParsingService:
    parser_classes: dict[str, type[BaseVideoParser]] = {
        'youtube': YouTubeParser,
        'vk': VKVideoParser,
    }

    def __init__(
        self,
        ingestion_service: VideoIngestionService | None = None,
    ):
        self.ingestion_service = ingestion_service or VideoIngestionService()

    def get_parser(self, provider: str) -> BaseVideoParser:
        parser_class = self.parser_classes.get(provider)
        if parser_class is None:
            raise UnknownVideoProviderError(f'Unknown video provider: {provider}')
        return parser_class()

    def parse_and_save_playlist(self, playlist: Playlist) -> VideoIngestionResult:
        if not playlist.source_url:
            raise MissingVideoSourceUrlError(
                f'Missing source URL for Playlist: {playlist.pk}'
            )

        result = self.get_parser(playlist.provider).parse(playlist.source_url)
        return self.ingestion_service.save(playlist=playlist, result=result)
