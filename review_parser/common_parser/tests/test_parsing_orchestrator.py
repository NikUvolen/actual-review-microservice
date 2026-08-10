import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import override_settings

from common_parser.models import Branch, BranchProvider, Organization, Playlist
from common_parser.parsing.ingestion import IngestionResult
from common_parser.parsing.video.ingestion import VideoIngestionResult
from common_parser.services import parsing_orchestrator
from common_parser.services.parsing_orchestrator import ParsingOrchestrator


@pytest.fixture
def branch_provider() -> BranchProvider:
    user = get_user_model().objects.create_user(username='orchestrator-user')
    organization = Organization.objects.create(
        name="Test Org",
        inn="1234567890",
        user=user,
    )
    branch = Branch.objects.create(
        organization=organization,
        city="Irkutsk",
        address="Test address",
    )
    return BranchProvider.objects.create(
        branch=branch,
        provider="2gis",
        source_url="https://2gis.ru/irkutsk/firm/123",
    )


@pytest.mark.django_db
def test_parsing_orchestrator_gets_branch_provider(branch_provider):
    orchestrator = ParsingOrchestrator()

    result = orchestrator.get_branch_provider(branch_provider.pk)

    assert result == branch_provider


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_parsing_orchestrator_runs_sync_parsing(branch_provider):
    class FakeParsingService:
        called_with: BranchProvider | None = None

        def parse_and_save_provider_reviews(
            self,
            branch_provider: BranchProvider,
        ) -> IngestionResult:
            self.__class__.called_with = branch_provider
            return IngestionResult(
                parsed_count=5,
                created_count=3,
                skipped_count=2,
            )

    service = FakeParsingService()
    orchestrator = ParsingOrchestrator(parsing_service=service)

    result = orchestrator.parse_branch_provider_sync(branch_provider.pk)

    assert FakeParsingService.called_with == branch_provider
    assert result.parsed_count == 5
    assert result.created_count == 3
    assert result.skipped_count == 2


@pytest.mark.django_db
@override_settings(DEBUG=False)
def test_parsing_orchestrator_blocks_sync_parsing_outside_debug(
    branch_provider,
):
    with pytest.raises(PermissionDenied, match='debug mode'):
        ParsingOrchestrator().parse_branch_provider_sync(branch_provider.pk)


@pytest.mark.django_db
def test_parsing_orchestrator_enqueues_async_task(monkeypatch, branch_provider):
    class FakeTaskResult:
        id = "task-123"

    class FakeCeleryApp:
        called_name: str | None = None
        called_args: list[int] | None = None

        def send_task(self, name: str, args: list[int]):
            self.__class__.called_name = name
            self.__class__.called_args = args
            return FakeTaskResult()

    monkeypatch.setattr(parsing_orchestrator, "celery_app", FakeCeleryApp())

    orchestrator = ParsingOrchestrator()

    task_id = orchestrator.parse_branch_provider_async(branch_provider.pk)

    assert task_id == "task-123"
    assert FakeCeleryApp.called_name == "parse_branch_reviews_async"
    assert FakeCeleryApp.called_args == [branch_provider.pk]


@pytest.mark.django_db
def test_parsing_orchestrator_enqueues_all_branch_provider_tasks(
    monkeypatch,
    branch_provider,
):
    second_provider = BranchProvider.objects.create(
        branch=branch_provider.branch,
        provider="yandex",
        source_url="https://yandex.ru/maps/org/1009077078/reviews/",
    )
    inactive_provider = BranchProvider.objects.create(
        branch=branch_provider.branch,
        provider="vlru",
        source_url="https://www.vl.ru/test-company",
        is_active=False,
    )

    class FakeTaskResult:
        def __init__(self, task_id: str):
            self.id = task_id

    class FakeCeleryApp:
        calls: list[tuple[str, list[int]]] = []

        def send_task(self, name: str, args: list[int]):
            self.__class__.calls.append((name, args))
            return FakeTaskResult(f"task-{args[0]}")

    monkeypatch.setattr(parsing_orchestrator, "celery_app", FakeCeleryApp())

    task_ids = ParsingOrchestrator().parse_branch_providers_async(
        branch_provider.branch_id
    )

    assert task_ids == [
        f"task-{branch_provider.pk}",
        f"task-{second_provider.pk}",
    ]
    assert FakeCeleryApp.calls == [
        ("parse_branch_reviews_async", [branch_provider.pk]),
        ("parse_branch_reviews_async", [second_provider.pk]),
    ]
    assert inactive_provider.pk is not None


@pytest.mark.django_db
def test_parsing_orchestrator_enqueues_all_active_branch_providers(
    monkeypatch,
    branch_provider,
):
    inactive_provider = BranchProvider.objects.create(
        branch=branch_provider.branch,
        provider="yandex",
        source_url="https://yandex.ru/maps/org/1009077078/reviews/",
        is_active=False,
    )
    second_active_provider = BranchProvider.objects.create(
        branch=branch_provider.branch,
        provider="vlru",
        source_url="https://www.vl.ru/test-company",
    )

    class FakeTaskResult:
        def __init__(self, task_id: str):
            self.id = task_id

    class FakeCeleryApp:
        calls: list[tuple[str, list[int]]] = []

        def send_task(self, name: str, args: list[int]):
            self.__class__.calls.append((name, args))
            return FakeTaskResult(f"task-{args[0]}")

    monkeypatch.setattr(parsing_orchestrator, "celery_app", FakeCeleryApp())

    task_ids = ParsingOrchestrator().parse_active_branch_providers_async()

    assert task_ids == [
        f"task-{branch_provider.pk}",
        f"task-{second_active_provider.pk}",
    ]
    assert FakeCeleryApp.calls == [
        ("parse_branch_reviews_async", [branch_provider.pk]),
        ("parse_branch_reviews_async", [second_active_provider.pk]),
    ]
    assert inactive_provider.pk is not None


def test_parsing_orchestrator_returns_async_result(monkeypatch):
    class FakeAsyncResult:
        def __init__(self, task_id: str):
            self.task_id = task_id

    monkeypatch.setattr(parsing_orchestrator, "AsyncResult", FakeAsyncResult)

    result = ParsingOrchestrator().get_task_result("task-123")

    assert isinstance(result, FakeAsyncResult)
    assert result.task_id == "task-123"


@pytest.fixture
def playlist(branch_provider) -> Playlist:
    return Playlist.objects.create(
        organization=branch_provider.branch.organization,
        provider='youtube',
        source_url='https://www.youtube.com/@example/videos',
    )


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_parsing_orchestrator_runs_sync_video_parsing(playlist):
    class FakeVideoParsingService:
        called_with = None
        parser_classes = {'youtube': object}

        def parse_and_save_playlist(self, parsed_playlist):
            self.__class__.called_with = parsed_playlist
            return VideoIngestionResult(2, 1, 1, 0)

    service = FakeVideoParsingService()
    orchestrator = ParsingOrchestrator(video_parsing_service=service)

    result = orchestrator.parse_playlist_sync(playlist.pk)

    assert FakeVideoParsingService.called_with == playlist
    assert result == VideoIngestionResult(2, 1, 1, 0)


@pytest.mark.django_db
@override_settings(DEBUG=False)
def test_parsing_orchestrator_blocks_sync_video_parsing_outside_debug(playlist):
    with pytest.raises(PermissionDenied, match='debug mode'):
        ParsingOrchestrator().parse_playlist_sync(playlist.pk)


@pytest.mark.django_db
def test_parsing_orchestrator_enqueues_video_task(monkeypatch, playlist):
    class FakeTaskResult:
        id = 'video-task-123'

    class FakeCeleryApp:
        called_name = None
        called_args = None

        def send_task(self, name, args):
            self.__class__.called_name = name
            self.__class__.called_args = args
            return FakeTaskResult()

    monkeypatch.setattr(parsing_orchestrator, 'celery_app', FakeCeleryApp())

    task_id = ParsingOrchestrator().parse_playlist_async(playlist.pk)

    assert task_id == 'video-task-123'
    assert FakeCeleryApp.called_name == 'parse_playlist_videos_async'
    assert FakeCeleryApp.called_args == [playlist.pk]


@pytest.mark.django_db
def test_parsing_orchestrator_enqueues_all_supported_video_providers(
    monkeypatch,
    playlist,
):
    vk_playlist = Playlist.objects.create(
        organization=playlist.organization,
        provider='vk',
        source_url='https://vk.com/video',
    )
    enqueued = []

    monkeypatch.setattr(
        ParsingOrchestrator,
        '_enqueue_playlist',
        lambda self, item: enqueued.append(item.pk) or f'task-{item.pk}',
    )

    task_ids = ParsingOrchestrator().parse_all_playlists_async()

    assert task_ids == [f'task-{playlist.pk}', f'task-{vk_playlist.pk}']
    assert enqueued == [playlist.pk, vk_playlist.pk]
