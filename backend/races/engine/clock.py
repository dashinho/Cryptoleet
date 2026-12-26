"""The time source of the game: the server's clock decides, so all game time goes through this."""
import asyncio
import time
from collections.abc import Callable
from typing import Protocol


class Timer(Protocol):
    def cancel(self) -> None: ...


class Clock:
    def now(self) -> int:
        """Epoch milliseconds."""
        return time.time_ns() // 1_000_000

    def call_later(self, ms: int, fn: Callable[[], None]) -> Timer:
        return asyncio.get_running_loop().call_later(max(0, ms) / 1000, fn)
