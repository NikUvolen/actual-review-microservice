import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.urls import reverse

from common_parser.models import Organization


@pytest.mark.parametrize(
    ('path', 'method', 'tag'),
    [
        ('/v1/organization/', 'get', 'Organization'),
        ('/v1/branches/', 'get', 'Branches'),
        (
            '/v1/branches/{branch_id}/providers/',
            'get',
            'Review providers',
        ),
        ('/v1/branches/{branch_id}/reviews/', 'get', 'Reviews'),
        (
            '/v1/branch-providers/{branch_provider_id}/parse/',
            'post',
            'Parsing',
        ),
        ('/v1/playlists/', 'get', 'Video channels'),
        ('/v1/videos/', 'get', 'Videos'),
    ],
)
def test_swagger_groups_operations_by_domain(client, path, method, tag):
    response = client.get(reverse('schema-json', kwargs={'format': 'json'}))

    assert response.status_code == 200
    assert response.json()['paths'][path][method]['tags'] == [tag]


def test_swagger_session_auth_urls_match_active_configuration():
    swagger_settings = settings.SWAGGER_SETTINGS

    if swagger_settings['USE_SESSION_AUTH']:
        assert swagger_settings['LOGIN_URL'] == 'rest_framework:login'
        assert swagger_settings['LOGOUT_URL'] == 'swagger-session-logout'
        assert reverse('rest_framework:login') == '/api-auth/login/'
        assert reverse('swagger-session-logout') == '/swagger/session/logout/'
    else:
        assert swagger_settings['LOGIN_URL'] is None
        assert swagger_settings['LOGOUT_URL'] is None


@pytest.mark.django_db
def test_debug_session_auth_works_without_jwt(client):
    authentication_classes = settings.REST_FRAMEWORK[
        'DEFAULT_AUTHENTICATION_CLASSES'
    ]
    session_auth = 'rest_framework.authentication.SessionAuthentication'
    if session_auth not in authentication_classes:
        pytest.skip('Session authentication is disabled outside DEBUG.')

    user = get_user_model().objects.create_user(username='swagger-session-user')
    Organization.objects.create(
        user=user,
        name='Swagger session organization',
        inn='123456789012',
    )
    client.force_login(user)

    response = client.get(reverse('organization-detail'))

    assert response.status_code == 200


def test_swagger_does_not_persist_jwt_between_page_loads():
    assert settings.SWAGGER_SETTINGS['PERSIST_AUTH'] is False


@pytest.mark.django_db
def test_debug_swagger_logout_accepts_get_and_clears_session(client):
    if not settings.SWAGGER_SETTINGS['USE_SESSION_AUTH']:
        pytest.skip('Swagger session authentication is disabled outside DEBUG.')

    user = get_user_model().objects.create_user(username='swagger-logout-user')
    client.force_login(user)

    response = client.get(reverse('swagger-session-logout'))

    assert response.status_code == 302
    assert response.url == reverse('schema-swagger-ui')
    assert '_auth_user_id' not in client.session
