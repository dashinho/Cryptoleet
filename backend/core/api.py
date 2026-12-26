"""The base class of every /api view."""
from typing import Any

from django.conf import settings
from rest_framework.views import APIView

from core.body import UNDEFINED, read_json
from core.client import client_ip
from core.errors import ApiError, no_such_route
from core.limits import RateLimiter

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


class ApiView(APIView):
    """Adds the rate limit, strict JSON bodies (`self.body`) and 404 for methods a route lacks."""

    http_method_names = ["get", "head", "post", "put"]
    limiter = RateLimiter()  # shared by every view that doesn't set its own
    limit_setting = "RATE_LIMIT_MAX"
    body: Any = UNDEFINED

    def initial(self, request, *args, **kwargs):
        if not self._has(request.method):
            request._request.route_missing = True
            raise no_such_route()
        self.usage = self.limiter.hit(client_ip(request._request), getattr(settings, self.limit_setting))
        if self.usage.exceeded:
            raise ApiError(429, "rate_limited", "too many requests, try again in a minute")
        super().initial(request, *args, **kwargs)
        if request.method not in SAFE_METHODS:
            self.body = read_json(request._request)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        # DRF adds Allow and Vary; the API never sent them.
        for name in ("Allow", "Vary"):
            self.headers.pop(name, None)
            del response[name]
        if hasattr(self, "usage"):
            for name, value in self.usage.headers.items():
                response[name] = value
        return response

    def _has(self, method: str) -> bool:
        name = method.lower()
        return name in self.http_method_names and hasattr(self, name)
