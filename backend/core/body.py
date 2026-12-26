"""Reads JSON request bodies with the statuses and messages the Node API gives."""
from typing import Any

from django.http import HttpRequest

from core.errors import ApiError
from core.strict_json import loads

MAX_BODY_BYTES = 16 * 1024


class Undefined:
    """No body at all, which is different from a JSON null."""

    def __repr__(self) -> str:
        return "UNDEFINED"


UNDEFINED = Undefined()


def read_json(request: HttpRequest) -> Any:
    length = int(request.META.get("CONTENT_LENGTH") or 0)
    kind = request.META.get("CONTENT_TYPE", "").split(";")[0].strip().lower()
    if not kind and length == 0:
        return UNDEFINED
    if kind != "application/json":
        raise ApiError(415, "unsupported_media_type", "send application/json")
    if length > MAX_BODY_BYTES:
        raise ApiError(413, "too_large", "request body too large")
    if length == 0:
        raise ApiError(400, "bad_request", "Body cannot be empty when content-type is set to 'application/json'")
    try:
        return loads(request.body.decode("utf-8", "replace").removeprefix("\ufeff"))
    except ValueError:
        raise ApiError(400, "bad_request", "Body is not valid JSON but content-type is set to 'application/json'") from None
