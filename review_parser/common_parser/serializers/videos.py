from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from common_parser.models import Playlist, Video
from common_parser.api_settings import MAX_VIDEO_PAGE_SIZE
from common_parser.validators import (
    validate_vk_video_source_url,
    validate_youtube_channel_url,
)


class VideoSerializer(serializers.ModelSerializer):
    provider = serializers.CharField(source='playlist.provider', read_only=True)
    class Meta:
        model = Video
        fields = (
            'id',
            'playlist',
            'provider',
            'external_id',
            'content_type',
            'url',
            'title',
            'description',
            'author',
            'duration_seconds',
            'preview_url',
            'published_date',
            'view_count',
            'like_count',
            'comment_count',
        )
        read_only_fields = fields


class PlaylistSerializer(serializers.ModelSerializer):
    video_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Playlist
        fields = (
            'id',
            'organization',
            'title',
            'provider',
            'source_url',
            'external_playlist_id',
            'last_parse_time',
            'video_count',
        )
        read_only_fields = (
            'organization',
            'title',
            'external_playlist_id',
            'last_parse_time',
            'video_count',
        )

    def validate(self, attrs):
        provider = attrs.get('provider', getattr(self.instance, 'provider', None))
        source_url = attrs.get('source_url', getattr(self.instance, 'source_url', None))

        validators = {
            'youtube': validate_youtube_channel_url,
            'vk': validate_vk_video_source_url,
        }
        validator = validators.get(provider)
        if validator is None:
            raise serializers.ValidationError({
                'provider': 'Unsupported video provider.'
            })
        if source_url:
            try:
                validator(source_url)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({
                    'source_url': exc.messages[0]
                }) from exc

        organization = (
            self.instance.organization
            if self.instance
            else self.context.get('organization')
        )
        if organization and source_url:
            duplicates = Playlist.objects.filter(
                organization=organization,
                source_url=source_url,
            )
            if self.instance:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError({
                    'source_url': 'This channel is already attached to the organization.'
                })
        return attrs


class VideoFilterSerializer(serializers.Serializer):
    playlist = serializers.IntegerField(required=False, min_value=1)
    provider = serializers.ChoiceField(
        required=False,
        choices=Playlist.PROVIDER_CHOICES,
    )
    content_type = serializers.ChoiceField(
        required=False,
        choices=Video.ContentType.choices,
    )
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    ordering = serializers.ChoiceField(
        required=False,
        default='-published_date',
        choices=(
            '-published_date',
            'published_date',
            '-view_count',
            'view_count',
            '-like_count',
            'like_count',
        ),
    )
    page_size = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=MAX_VIDEO_PAGE_SIZE,
    )

    def validate(self, attrs):
        date_from = attrs.get('date_from')
        date_to = attrs.get('date_to')
        if date_from and date_to and date_from > date_to:
            raise serializers.ValidationError({
                'date_to': 'date_to must be greater than or equal to date_from.'
            })
        return attrs
