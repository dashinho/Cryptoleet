"""Every error leaves the API as {"error": code, "message": text}, plus "issues" for bad input."""
from django.http import HttpRequest, JsonResponse
from rest_framework.response import Response

JSON = "application/json; charset=utf-8"


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, issues: list[dict] | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.issues = status, code, message, issues

    @property
    def body(self) -> dict:
        body = {"error": self.code, "message": self.message}
        return body if self.issues is None else body | {"issues": self.issues}


def no_such_route() -> ApiError:
    return ApiError(404, "not_found", "no such route")


def respond(err: ApiError) -> JsonResponse:
    """For code outside a view: middleware and Django's error handlers."""
    return JsonResponse(err.body, status=err.status, content_type=JSON, json_dumps_params={"separators": (",", ":")})


def exception_handler(exc: Exception, context: dict) -> Response | None:
    """For views. Returning None lets Django log anything unexpected and answer with server_error."""
    return Response(exc.body, status=exc.status) if isinstance(exc, ApiError) else None


def not_found(request: HttpRequest, exception: Exception) -> JsonResponse:
    return respond(no_such_route())


def server_error(request: HttpRequest) -> JsonResponse:
    return respond(ApiError(500, "server_error", "something went wrong"))
