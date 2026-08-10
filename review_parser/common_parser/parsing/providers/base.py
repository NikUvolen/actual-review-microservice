from abc import ABC, abstractmethod
from collections.abc import Callable

from common_parser.parsing.dto import ParseResult, ParsedReview


class BaseReviewParser(ABC):
    provider: str

    @abstractmethod
    def parse(
        self,
        source_url: str,
        *,
        stop_when_seen: Callable[[ParsedReview], bool] | None = None,
    ) -> ParseResult:
        """
        Parse reviews from the given URL.

        Args:
            source_url (str): The URL to parse reviews from.
            stop_when_seen: Returns true when a review is already stored.
                Parsers use it to stop newest-first pagination early.
        """
        pass
