from django.db import IntegrityError
from rest_framework.response import Response

from accounts import sessions
from accounts.models import Session, User
from accounts.passwords import check_password, hash_password
from core.api import ApiView
from core.errors import ApiError
from core.limits import RateLimiter
from core.text import JS_WHITESPACE
from core.times import iso
from core.validation import Rule, parse, pattern, text
from progression.avatars import valid_avatar

valid_username: Rule = pattern(r"[a-z0-9_]{3,20}", "must be 3 to 20 lowercase letters, digits or _")

_address = pattern(
    r"(?:[A-Za-z0-9_'+\-]+\.)*[A-Za-z0-9_'+\-]*[A-Za-z0-9_+-]@(?:[A-Za-z0-9][A-Za-z0-9\-]*\.)+[A-Za-z]{2,}",
    "must be a valid email address",
)
_at_most_254 = text(maximum=254)


def email(value):
    # Cleaned before the length check, so only the address itself counts.
    cleaned = value.strip(JS_WHITESPACE).lower() if isinstance(value, str) else value
    return _address(_at_most_254(cleaned))


SIGNUP = {"email": email, "username": valid_username, "password": text(8, 128, "must be at least 8 characters", "must be at most 128 characters")}
LOGIN = {"email": email, "password": text(1, 128)}


def public_user(user: User) -> dict:
    return {"id": str(user.id), "username": user.username, "email": user.email, "avatar": valid_avatar(user.avatar), "createdAt": iso(user.created_at)}


def current_session(request) -> Session | None:
    return sessions.find(request.META.get("HTTP_COOKIE", ""))


def require_user(request) -> User:
    if session := current_session(request):
        return session.user
    raise ApiError(401, "not_logged_in", "log in first")


class Signup(ApiView):
    limiter = RateLimiter()
    limit_setting = "AUTH_RATE_LIMIT_MAX"

    def post(self, request):
        body = parse(self.body, SIGNUP)
        try:
            user = User.objects.create(email=body["email"], username=body["username"], password_hash=hash_password(body["password"]))
        except IntegrityError as err:
            if getattr(err.__cause__, "sqlstate", None) != "23505":
                raise
            field = "username" if "username" in (err.__cause__.diag.constraint_name or "") else "email"
            raise ApiError(409, f"{field}_taken", f"that {field} is already registered") from None
        return Response({"user": public_user(user)}, status=201, headers={"Set-Cookie": sessions.start(user)})


class Login(ApiView):
    limiter = RateLimiter()
    limit_setting = "AUTH_RATE_LIMIT_MAX"

    def post(self, request):
        body = parse(self.body, LOGIN)
        user = User.objects.filter(email=body["email"]).first()
        # One answer for an unknown email and a wrong password, after the same work.
        if not check_password(user.password_hash if user else None, body["password"]):
            raise ApiError(401, "invalid_credentials", "wrong email or password")
        return Response({"user": public_user(user)}, headers={"Set-Cookie": sessions.start(user)})


class Logout(ApiView):
    def post(self, request):
        return Response(status=204, headers={"Set-Cookie": sessions.end(request.META.get("HTTP_COOKIE", ""))})


class Me(ApiView):
    """Guests get {"user": null}, not a 401: the site asks on every page load, and browsers log
    every 4xx answer as a console error."""

    def get(self, request):
        session = current_session(request)
        return Response({"user": public_user(session.user) if session else None})
