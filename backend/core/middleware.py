import itertools
import logging
import re
import time

from django.conf import settings
from django.http import HttpRequest
from django.urls import Resolver404, resolve

from core.api import SAFE_METHODS
from core.client import client_ip
from core.errors import ApiError, respond
from core.metrics import http_duration, http_requests

log = logging.getLogger("api")


def route_label(request: HttpRequest) -> str:
    """The route's pattern (/api/users/:username), never the real URL, so there are few values."""
    if getattr(request, "route_missing", False):
        return "unknown"
    try:
        match = request.resolver_match or resolve(request.path_info)
    except Resolver404:
        return "unknown"
    return "/" + re.sub(r"<(?:\w+:)?(\w+)>", r":\1", match.route)


class RequestLogMiddleware:
    """Logs each request and its answer like Fastify, and counts it for Prometheus."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.ids = itertools.count(1)

    def __call__(self, request):
        started = time.perf_counter()
        req_id = f"req-{next(self.ids):x}"
        req = {"method": request.method, "url": request.get_full_path(), "host": request.META.get("HTTP_HOST", ""), "remoteAddress": client_ip(request)}
        log.info("incoming request", extra={"fields": {"reqId": req_id, "req": req}})
        response = self.get_response(request)
        seconds = time.perf_counter() - started
        log.info("request completed", extra={"fields": {"reqId": req_id, "res": {"statusCode": response.status_code}, "responseTime": seconds * 1000}})
        labels = (request.method, route_label(request), str(response.status_code))
        http_requests.labels(*labels).inc()
        http_duration.labels(*labels).observe(seconds)
        return response


class OriginMiddleware:
    """CSRF: a request that changes something must come from one of the app's own pages."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method not in SAFE_METHODS and request.META.get("HTTP_ORIGIN") not in settings.ALLOWED_ORIGINS:
            return respond(ApiError(403, "bad_origin", "origin not allowed"))
        return self.get_response(request)
