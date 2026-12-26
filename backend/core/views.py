from django.db import connection
from django.http import Http404, HttpRequest, HttpResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from rest_framework.response import Response

from core.api import ApiView


class Health(ApiView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("select 1")
        return Response({"ok": True})


def metrics(request: HttpRequest) -> HttpResponse:
    if request.method not in ("GET", "HEAD"):
        raise Http404
    return HttpResponse(generate_latest(), content_type=CONTENT_TYPE_LATEST)
