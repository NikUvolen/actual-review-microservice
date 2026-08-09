from abc import ABC, abstractmethod

from common_parser.parsing.video.dto import VideoParseResult


class BaseVideoParser(ABC):
    provider: str

    @abstractmethod
    def parse(self, source_url: str) -> VideoParseResult:
        raise NotImplementedError
