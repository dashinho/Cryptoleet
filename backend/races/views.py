from uuid import UUID

from rest_framework.response import Response

from accounts.views import current_session, valid_username
from core.api import ApiView
from core.errors import ApiError
from core.times import from_ms
from core.validation import optional, parse, pattern, query, query_int, uuid_text
from progression.views import user_not_found
from races import selectors

cursor = pattern(r"[0-9]{1,15}:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "must be a cursor from a previous page")


class History(ApiView):
    def get(self, request, username):
        name = parse({"username": username}, {"username": valid_username})["username"]
        page = parse(query(request), {"limit": optional(query_int(1, 50), 20), "before": optional(cursor)})
        before = None
        if page["before"]:
            ms, last_id = page["before"].split(":")
            before = (from_ms(int(ms)), UUID(last_id))
        history = selectors.history(name, page["limit"], before)
        if history is None:
            raise user_not_found(name)
        return Response(history)


class MatchDetail(ApiView):
    def get(self, request, id):
        match = UUID(parse({"id": id}, {"id": uuid_text})["id"])
        session = current_session(request)
        if detail := selectors.match_detail(match, session.user_id if session else None):
            return Response(detail)
        raise ApiError(404, "match_not_found", "no finished match with that id")
