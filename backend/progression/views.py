from django.utils import timezone
from rest_framework.response import Response

from accounts.models import User
from accounts.views import require_user, valid_username
from core.api import ApiView
from core.errors import ApiError
from core.validation import nullable, optional, parse, query, query_int, text
from progression import selectors
from progression.avatars import valid_avatar
from progression.models import UserAvatar


def user_not_found(name: str) -> ApiError:
    return ApiError(404, "user_not_found", f"no user {name}")


class Profile(ApiView):
    def get(self, request, username):
        name = parse({"username": username}, {"username": valid_username})["username"]
        if profile := selectors.profile(name):
            return Response(profile)
        raise user_not_found(name)


class Leaderboard(ApiView):
    def get(self, request):
        limit = parse(query(request), {"limit": optional(query_int(1, 100), 50)})["limit"]
        return Response({"players": selectors.leaderboard(limit)})


# The avatar views act on the logged-in user only: the id comes from the session, never from the
# request, so nobody can change someone else's avatar.


class Avatars(ApiView):
    def get(self, request):
        return Response({"avatars": selectors.avatar_catalogue(require_user(request))})


class EquipAvatar(ApiView):
    def put(self, request):
        user = require_user(request)
        code = parse(self.body, {"avatar": nullable(text(maximum=40))})["avatar"]
        # The page greys out locked avatars, but a hand-made request could still ask for one.
        if code is not None:
            if not valid_avatar(code):
                raise ApiError(400, "unknown_avatar", "no avatar with that code")
            if not UserAvatar.objects.filter(user=user, avatar_code=code).exists():
                raise ApiError(403, "avatar_locked", "that avatar is still locked")
        User.objects.filter(id=user.id).update(avatar=code, updated_at=timezone.now())
        return Response({"avatar": code})
