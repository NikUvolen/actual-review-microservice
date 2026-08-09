from typing import cast

from celery import Celery, current_app
from celery.result import AsyncResult
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from common_parser.models import Branch, BranchProvider, Playlist
from common_parser.parsing.ingestion import IngestionResult
from common_parser.services.review_parsing import ReviewParsingService
from common_parser.parsing.video.ingestion import VideoIngestionResult
from common_parser.services.video_parsing import VideoParsingService


celery_app = cast(Celery, current_app)


class ParsingOrchestrator:
    def __init__(
        self,
        parsing_service: ReviewParsingService | None = None,
        video_parsing_service: VideoParsingService | None = None,
    ):
        self.parsing_service = parsing_service or ReviewParsingService()
        self.video_parsing_service = video_parsing_service or VideoParsingService()

    def _enqueue_branch_provider(self, branch_provider: BranchProvider) -> str:
        task = celery_app.send_task(
            'parse_branch_reviews_async',
            args=[branch_provider.pk],
        )
        return task.id

    def _enqueue_playlist(self, playlist: Playlist) -> str:
        task = celery_app.send_task(
            'parse_playlist_videos_async',
            args=[playlist.pk],
        )
        return task.id

    def get_branch_provider(self, branch_provider_id: int) -> BranchProvider:
        return get_object_or_404(
            BranchProvider,
            pk=branch_provider_id,
            is_active=True,
            branch__is_active=True,
        )

    def parse_branch_provider_sync(
        self,
        branch_provider_id: int,
    ) -> IngestionResult:
        if not settings.DEBUG:
            raise PermissionDenied(
                'Synchronous parsing is available only in debug mode.'
            )

        branch_provider = self.get_branch_provider(branch_provider_id)

        return self.parsing_service.parse_and_save_provider_reviews(
            branch_provider=branch_provider
        )

    def parse_branch_provider_async(
        self,
        branch_provider_id: int,
    ) -> str:
        branch_provider = self.get_branch_provider(branch_provider_id)

        return self._enqueue_branch_provider(branch_provider)

    def parse_branch_providers_async(self, branch_id: int) -> list[str]:
        get_object_or_404(Branch, pk=branch_id, is_active=True)

        branch_providers = BranchProvider.objects.filter(
            branch_id=branch_id,
            is_active=True,
            branch__is_active=True,
        ).order_by('pk')

        task_ids: list[str] = []

        for branch_provider in branch_providers:
            task_id = self._enqueue_branch_provider(branch_provider)
            task_ids.append(task_id)

        return task_ids

    def get_task_result(self, task_id: str) -> AsyncResult:
        return AsyncResult(task_id)

    def get_playlist(self, playlist_id: int) -> Playlist:
        return get_object_or_404(Playlist, pk=playlist_id)

    def parse_playlist_sync(self, playlist_id: int) -> VideoIngestionResult:
        if not settings.DEBUG:
            raise PermissionDenied(
                'Synchronous parsing is available only in debug mode.'
            )
        return self.video_parsing_service.parse_and_save_playlist(
            self.get_playlist(playlist_id)
        )

    def parse_playlist_async(self, playlist_id: int) -> str:
        return self._enqueue_playlist(self.get_playlist(playlist_id))

    def parse_all_playlists_async(self) -> list[str]:
        return [
            self._enqueue_playlist(playlist)
            for playlist in Playlist.objects.filter(
                provider__in=self.video_parsing_service.parser_classes.keys(),
            ).order_by('pk')
        ]

    def parse_active_branch_providers_async(self) -> list[str]:
        branch_providers = BranchProvider.objects.filter(
            is_active=True,
            branch__is_active=True,
        ).order_by('pk')

        task_ids: list[str] = []

        for branch_provider in branch_providers:
            task_id = self._enqueue_branch_provider(branch_provider)
            task_ids.append(task_id)

        return task_ids
