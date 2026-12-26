"""Requests per minute per client address, in fixed one-minute windows.

Counted in memory: the API runs as one process, so the numbers are exact.
"""
import math
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass

WINDOW_SECONDS = 60
MAX_CLIENTS = 5000


@dataclass(frozen=True)
class Usage:
    limit: int
    remaining: int
    reset_seconds: int
    exceeded: bool

    @property
    def headers(self) -> dict[str, str]:
        headers = {
            "x-ratelimit-limit": str(self.limit),
            "x-ratelimit-remaining": str(self.remaining),
            "x-ratelimit-reset": str(self.reset_seconds),
        }
        return headers | {"retry-after": str(self.reset_seconds)} if self.exceeded else headers


class RateLimiter:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._windows: OrderedDict[str, tuple[float, int]] = OrderedDict()  # least recent first

    def hit(self, client: str, limit: int) -> Usage:
        now = self._clock()
        with self._lock:
            ends, count = self._windows.get(client, (0.0, 0))
            if ends <= now:
                ends, count = now + WINDOW_SECONDS, 0
            count += 1
            self._windows[client] = (ends, count)
            self._windows.move_to_end(client)
            if len(self._windows) > MAX_CLIENTS:
                self._windows.popitem(last=False)
        return Usage(limit, max(0, limit - count), math.ceil(ends - now), count > limit)
