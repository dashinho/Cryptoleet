"""Runs programs through the judge's sandbox. The generator never executes code itself: every check is
a `run` job on the validation queue (judge/worker/jobs.py), which race jobs always overtake."""
import json
import time
import uuid
from typing import Literal, NamedTuple, Protocol

from pydantic import BaseModel, ConfigDict, ValidationError
from redis import Redis
from redis.exceptions import RedisError

from core import strict_json

VALIDATION_QUEUE = "judge:queue:validation"


class RunLimits(NamedTuple):
    time_ms: int
    memory_mb: int


class ProgramRun(NamedTuple):
    args: list[str] = []
    stdin: str = ""


class _Result(BaseModel):
    model_config = ConfigDict(extra="ignore")


class RunOutcome(_Result):
    status: Literal["OK", "TLE", "MLE", "RE"]
    exitCode: int | None = None
    timeMs: int
    stdout: str = ""
    stderr: str = ""


class CompileOutcome(_Result):
    ok: bool
    output: str = ""


class RunResult(_Result):
    compile: CompileOutcome
    runs: list[RunOutcome]


class JudgeError(Exception):
    """The judge gave no answer, so nothing is known about the program."""


class JudgeRunner(Protocol):
    def run(self, lang: str, code: str, limits: RunLimits, runs: list[ProgramRun]) -> RunResult: ...


class RedisJudgeRunner:
    """One job at a time. Results come back on a list of this process only, so two generators never
    read each other's."""

    def __init__(self, url: str, timeout_ms: int):
        self._timeout_ms = timeout_ms
        self._reply_to = f"judge:results:generator:{uuid.uuid4()}"
        self._redis = Redis.from_url(url, decode_responses=True, encoding_errors="replace", socket_connect_timeout=5, socket_timeout=15)
        try:
            self._redis.ping()
        except RedisError as err:
            raise JudgeError(f"could not reach Redis: {err}") from err

    def run(self, lang: str, code: str, limits: RunLimits, runs: list[ProgramRun]) -> RunResult:
        job_id = str(uuid.uuid4())
        job = {
            "id": job_id,
            "kind": "run",
            "replyTo": self._reply_to,
            "lang": lang,
            "code": code,
            "limits": {"timeMs": limits.time_ms, "memoryMb": limits.memory_mb},
            "runs": [r._asdict() for r in runs],
        }
        try:
            self._redis.rpush(VALIDATION_QUEUE, json.dumps(job))
            return self._wait(job_id)
        except RedisError as err:
            raise JudgeError(f"lost the connection to Redis: {err}") from err

    def _wait(self, job_id: str) -> RunResult:
        deadline = time.monotonic() + self._timeout_ms / 1000
        while (left := deadline - time.monotonic()) > 0:
            item = self._redis.blpop([self._reply_to], min(max(left, 0.1), 5))
            if not item:
                continue
            try:
                result = strict_json.loads(item[1])
                if result["id"] != job_id:
                    continue  # the late answer to a job we gave up on
                if "error" not in result:
                    return RunResult.model_validate(result)
            except (ValueError, KeyError, TypeError, ValidationError):
                continue
            raise JudgeError(f"judge error: {result['error']}")
        raise JudgeError(f"no result from the judge within {self._timeout_ms} ms (is a judge worker running?)")

    def close(self) -> None:
        try:
            self._redis.delete(self._reply_to)
        except RedisError:
            pass
        self._redis.close()
