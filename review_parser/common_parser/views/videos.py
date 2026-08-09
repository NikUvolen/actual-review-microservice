import logging

from django.db.models import Count, F, QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from common_parser.api_settings import (
    DEFAULT_VIDEO_PAGE_SIZE,
    MAX_VIDEO_PAGE_SIZE,
)
from common_parser.models import Playlist, Video
from common_parser.serializers import (
    PlaylistSerializer,
    VideoFilterSerializer,
    VideoSerializer,
)
from common_parser.services.parsing_orchestrator import ParsingOrchestrator
from common_parser.views.crud import OrganizationAccessMixin


logger = logging.getLogger(__name__)


class VideoPagination(PageNumberPagination):
    page_size = DEFAULT_VIDEO_PAGE_SIZE
    page_size_query_param = 'page_size'
    max_page_size = MAX_VIDEO_PAGE_SIZE


class PlaylistListCreateAPIView(
    OrganizationAccessMixin,
    generics.ListCreateAPIView,
):
    serializer_class = PlaylistSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Playlist.objects.none()
        return (
            Playlist.objects
            .filter(organization=self.get_organization())
            .annotate(video_count=Count('videos'))
            .order_by('pk')
        )

    def get_serializer_context(self):
        context = dict(super().get_serializer_context())
        if not getattr(self, 'swagger_fake_view', False):
            context['organization'] = self.get_organization()
        return context

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        playlist = serializer.save(organization=self.get_organization())

        try:
            task_id = ParsingOrchestrator().parse_playlist_async(playlist.pk)
        except Exception:
            logger.exception(
                'Failed to start initial video parsing task: playlist_id=%s',
                playlist.pk,
            )
            task_id = None

        playlist.video_count = 0
        return Response(
            {
                'playlist': self.get_serializer(playlist).data,
                'task_id': task_id,
                'status': 'NOT_STARTED' if task_id is None else 'PENDING',
            },
            status=status.HTTP_201_CREATED,
        )


class PlaylistDetailAPIView(
    OrganizationAccessMixin,
    generics.RetrieveUpdateDestroyAPIView,
):
    serializer_class = PlaylistSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Playlist.objects.none()
        return (
            Playlist.objects
            .filter(organization=self.get_organization())
            .annotate(video_count=Count('videos'))
        )

    def get_serializer_context(self):
        context = dict(super().get_serializer_context())
        if not getattr(self, 'swagger_fake_view', False):
            context['organization'] = self.get_organization()
        return context


class VideoListMixin:
    serializer_class = VideoSerializer
    pagination_class = VideoPagination

    def get_filters(self):
        serializer = VideoFilterSerializer(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def filter_queryset(self, queryset: QuerySet[Video]):
        filters = self.get_filters()
        if playlist_id := filters.get('playlist'):
            queryset = queryset.filter(playlist_id=playlist_id)
        if provider := filters.get('provider'):
            queryset = queryset.filter(playlist__provider=provider)
        if content_type := filters.get('content_type'):
            queryset = queryset.filter(content_type=content_type)
        if date_from := filters.get('date_from'):
            queryset = queryset.filter(published_date__date__gte=date_from)
        if date_to := filters.get('date_to'):
            queryset = queryset.filter(published_date__date__lte=date_to)
        ordering = filters['ordering']
        field_name = ordering.removeprefix('-')
        ordering_expression = (
            F(field_name).desc(nulls_last=True)
            if ordering.startswith('-')
            else F(field_name).asc(nulls_last=True)
        )
        return queryset.order_by(ordering_expression, '-pk')


class OrganizationVideoListAPIView(
    OrganizationAccessMixin,
    VideoListMixin,
    generics.ListAPIView,
):
    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Video.objects.none()
        return (
            Video.objects
            .filter(playlist__organization=self.get_organization())
            .select_related('playlist')
        )


class PlaylistVideoListAPIView(
    OrganizationAccessMixin,
    VideoListMixin,
    generics.ListAPIView,
):
    _playlist: Playlist | None = None

    def get_playlist(self) -> Playlist:
        if self._playlist is None:
            self._playlist = get_object_or_404(
                Playlist,
                pk=self.kwargs['playlist_id'],
                organization=self.get_organization(),
            )
        return self._playlist

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Video.objects.none()
        return (
            Video.objects
            .filter(
                playlist=self.get_playlist(),
            )
            .select_related('playlist')
        )
