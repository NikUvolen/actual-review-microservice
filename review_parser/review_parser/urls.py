from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from .yasg import urlpatterns as doc_urls
from django.conf import settings


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include('common_parser.urls')),

    path(
        'api/auth/token/',
        TokenObtainPairView.as_view(),
        name='token_obtain_pair'
    ),
    path(
        'api/auth/token/refresh/',
        TokenRefreshView.as_view(),
        name='token_refresh'
    ),
] + doc_urls

if settings.SWAGGER_SETTINGS['USE_SESSION_AUTH']:
    from .debug_views import swagger_session_logout

    urlpatterns += [
        path(
            'api-auth/',
            include('rest_framework.urls', namespace='rest_framework'),
        ),
        path(
            'swagger/session/logout/',
            swagger_session_logout,
            name='swagger-session-logout',
        ),
    ]

if settings.DEBUG:
    urlpatterns += [
        path('__debug__/', include('debug_toolbar.urls')),
    ]
