"""The judge workers' Redis queues. The workers know nothing about Django: the queue names and the
JSON messages are the contract (judge/worker/jobs.py)."""
import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import ConstantBackoff
from redis.exceptions import RedisError

from core.strict_json import loads
from races.engine.ports import JudgeResult

RACE_QUEUE = "judge:queue:race"
GAME_RESULTS = "judge:results:game"
VERDICTS = ("AC", "WA", "TLE", "MLE", "RE", "CE")

log = logging.getLogger("game")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def parse_result(raw: str) -> JudgeResult | None:
    """None if the result can't be used."""
    try:
        r = loads(raw)
    except ValueError:
        return None
    if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not isinstance(r.get("kind"), str):
        return None
    if isinstance(r.get("error"), str):
        return JudgeResult(r["id"], error=r["error"])
    if r["kind"] != "judge" or r.get("verdict") not in VERDICTS or not _is_number(r.get("testsPassed")) or not _is_number(r.get("testsTotal")):
        return None
    tests = r.get("tests")
    if isinstance(tests, list):
        items = [t if isinstance(t, dict) else {} for t in tests]
        tests = [{"passed": t.get("passed") is True, "stdout": t["stdout"] if isinstance(t.get("stdout"), str) else ""} for t in items]
    else:
        tests = None
    output = r.get("compileOutput")
    return JudgeResult(r["id"], r["verdict"], r["testsPassed"], r["testsTotal"], output if isinstance(output, str) else None, tests)


class RedisJudge:
    on_result: Callable[[JudgeResult], None]

    def __init__(self, url: str):
        options = {"decode_responses": True, "encoding_errors": "replace", "socket_connect_timeout": 2, "socket_timeout": 5}
        # A short outage delays a job; after about 5 s the player gets an error and can try again.
        # A job sent twice does no harm: the second result finds no waiting submission.
        self._commands = Redis.from_url(url, retry=Retry(ConstantBackoff(0.5), 10), **options)
        # BLPOP blocks its connection, so results get their own.
        self._results = Redis.from_url(url, **options)
        self._closing = False
        self._reader: asyncio.Task | None = None

    async def start(self) -> None:
        self._reader = asyncio.create_task(self._read_results())

    async def enqueue(self, job: dict[str, Any]) -> None:
        async with asyncio.timeout(5):
            await self._commands.rpush(RACE_QUEUE, json.dumps(job | {"replyTo": GAME_RESULTS}, separators=(",", ":")))

    async def _read_results(self) -> None:
        while not self._closing:
            try:
                item = await self._results.blpop([GAME_RESULTS], timeout=1)
            except (RedisError, OSError, TimeoutError):
                log.exception("reading judge results failed; retrying")
                await asyncio.sleep(1)
                continue
            if not item:
                continue
            try:
                if result := parse_result(item[1]):
                    self.on_result(result)
                else:
                    log.warning("ignored a malformed judge result", extra={"fields": {"raw": item[1][:200]}})
            except Exception:  # one bad result must not stop the reader
                log.exception("a judge result could not be handled")

    async def close(self) -> None:
        self._closing = True
        if self._reader:
            await self._reader  # at most 1 s: a result being read is not lost
        await self._commands.aclose()
        await self._results.aclose()
