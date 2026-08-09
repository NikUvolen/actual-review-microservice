from django.contrib.auth import logout
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET


@require_GET
def swagger_session_logout(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect('schema-swagger-ui')
