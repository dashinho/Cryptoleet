"""Log-in sessions: a signed JWT in the HttpOnly `sid` cookie, plus a row in `sessions`.

The signature lets a forged cookie be refused without a query. The row makes log-out immediate:
a JWT alone would stay valid until it expires. Only the SHA-256 of the cookie is stored.
"""
import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.db.models.functions import Now

from accounts.models import Session, User

COOKIE = "sid"
ALGORITHM = "HS256"


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def read_cookie(header: str) -> str | None:
    for part in header.split(";"):
        name, found, value = part.partition("=")
        if found and name.strip() == COOKIE:
            return value.strip() or None
    return None


def cookie(token: str, max_age: int) -> str:
    parts = [f"{COOKIE}={token}", "Path=/", "HttpOnly", "SameSite=Lax", f"Max-Age={max_age}"]
    return "; ".join(parts + ["Secure"] if settings.COOKIE_SECURE else parts)


def start(user: User) -> str:
    """Saves a new session and returns its Set-Cookie value."""
    now = int(time.time())
    expires = now + settings.SESSION_TTL_SECONDS
    # jti makes every token different, even two log-ins of one user in the same second.
    claims = {"sub": str(user.id), "jti": secrets.token_urlsafe(16), "iat": now, "exp": expires}
    token = jwt.encode(claims, settings.JWT_SECRET, ALGORITHM)
    Session.objects.create(user=user, token_hash=token_hash(token), expires_at=datetime.fromtimestamp(expires, timezone.utc))
    return cookie(token, settings.SESSION_TTL_SECONDS)


def find(cookie_header: str) -> Session | None:
    """The live session (with its user) behind a Cookie header."""
    token = read_cookie(cookie_header)
    if not token:
        return None
    live = Session.objects.select_related("user").filter(token_hash=token_hash(token), expires_at__gt=Now())
    # Cookies from the Node API are random text without dots. They work until they expire.
    if "." in token:
        try:
            # A little leeway: the database's clock, not this one, decides when a session ends.
            claims = jwt.decode(token, settings.JWT_SECRET, [ALGORITHM], leeway=timedelta(seconds=60), options={"require": ["sub", "jti", "iat", "exp"]})
        except jwt.InvalidTokenError:
            return None
        live = live.filter(user_id=claims["sub"])
    return live.first()


def end(cookie_header: str) -> str:
    """Deletes the session, if there is one, and returns the Set-Cookie value that clears it."""
    if session := find(cookie_header):
        session.delete()
    return cookie("", 0)


def delete_expired() -> int:
    return Session.objects.filter(expires_at__lt=Now()).delete()[0]
